import hashlib
from typing import List, Optional
from app.parsing.parsing_models import FileParseResult, ExtractedSymbol
from app.indexing.indexing_models import SemanticChunk


class ChunkingService:
    """Transforms raw source code and AST symbols into semantic chunks with accurate line citations."""

    def __init__(
        self,
        target_chunk_lines: int = 100,
        max_chunk_lines: int = 200,
        overlap_lines: int = 15,
        embedding_model: str = "all-MiniLM-L6-v2",
    ):
        self.target_chunk_lines = target_chunk_lines
        self.max_chunk_lines = max_chunk_lines
        self.overlap_lines = overlap_lines
        self.embedding_model = embedding_model

    def chunk_file(
        self,
        project_id: str,
        file_path: str,
        source_code: str,
        parse_result: Optional[FileParseResult] = None,
        file_id: Optional[int] = None,
    ) -> List[SemanticChunk]:
        """Splits source code into semantic chunks based on AST symbols and line boundaries."""
        if not source_code.strip():
            return []

        source_hash = hashlib.sha256(source_code.encode("utf-8")).hexdigest()
        lines = source_code.splitlines()
        total_lines = len(lines)

        # If no AST symbols are available (or parsing failed/unsupported), use fallback line chunking
        if not parse_result or not parse_result.symbols:
            return self._line_fallback_chunks(
                project_id=project_id,
                file_path=file_path,
                lines=lines,
                language=parse_result.language if parse_result else "text",
                source_hash=source_hash,
                file_id=file_id,
            )

        chunks: List[SemanticChunk] = []
        covered_lines = set()

        # Prioritize high-value AST symbols (functions, methods, classes, sql statements)
        for symbol in parse_result.symbols:
            symbol_lines_count = symbol.end_line - symbol.start_line + 1

            if symbol_lines_count <= self.max_chunk_lines:
                # Small/medium symbol: Keep intact as a single semantic unit
                header = f"// File: {file_path} (Lines {symbol.start_line}-{symbol.end_line})\n"
                if symbol.parent_symbol:
                    header += f"// Scope: {symbol.parent_symbol} > {symbol.name} ({symbol.symbol_type})\n"
                else:
                    header += f"// Symbol: {symbol.name} ({symbol.symbol_type})\n"

                chunk_content = header + symbol.source_text

                chunk = SemanticChunk.create(
                    project_id=project_id,
                    file_path=file_path,
                    language=symbol.language,
                    start_line=symbol.start_line,
                    end_line=symbol.end_line,
                    content=chunk_content,
                    source_hash=source_hash,
                    chunking_strategy="ast_symbol",
                    embedding_model=self.embedding_model,
                    symbol_name=symbol.name,
                    symbol_type=symbol.symbol_type,
                    parent_symbol=symbol.parent_symbol,
                    file_id=file_id,
                )
                chunks.append(chunk)

                for line_num in range(symbol.start_line, symbol.end_line + 1):
                    covered_lines.add(line_num)
            else:
                # Oversized symbol: split into overlapping contiguous slices
                sym_chunks = self._split_oversized_symbol(
                    project_id=project_id,
                    file_path=file_path,
                    symbol=symbol,
                    source_hash=source_hash,
                    file_id=file_id,
                )
                chunks.extend(sym_chunks)
                for line_num in range(symbol.start_line, symbol.end_line + 1):
                    covered_lines.add(line_num)

        # Check for uncovered code blocks (e.g. imports, script headers, main execution blocks)
        uncovered_chunks = self._chunk_uncovered_ranges(
            project_id=project_id,
            file_path=file_path,
            lines=lines,
            covered_lines=covered_lines,
            language=parse_result.language,
            source_hash=source_hash,
            file_id=file_id,
        )
        chunks.extend(uncovered_chunks)

        # Sort chunks by start line for clean sequential order
        chunks.sort(key=lambda c: (c.start_line, c.end_line))
        return chunks

    def _split_oversized_symbol(
        self,
        project_id: str,
        file_path: str,
        symbol: ExtractedSymbol,
        source_hash: str,
        file_id: Optional[int],
    ) -> List[SemanticChunk]:
        """Splits an oversized function, class, or script into sliding window chunks."""
        chunks = []
        sym_lines = symbol.source_text.splitlines()
        total_sym_lines = len(sym_lines)
        step = max(1, self.target_chunk_lines - self.overlap_lines)

        part = 1
        for i in range(0, total_sym_lines, step):
            slice_lines = sym_lines[i : i + self.target_chunk_lines]
            if not slice_lines:
                break

            actual_start = symbol.start_line + i
            actual_end = min(symbol.end_line, actual_start + len(slice_lines) - 1)

            header = f"// File: {file_path} (Lines {actual_start}-{actual_end})\n"
            header += f"// Symbol: {symbol.name} ({symbol.symbol_type}) [Part {part}]\n"
            content = header + "\n".join(slice_lines)

            chunk = SemanticChunk.create(
                project_id=project_id,
                file_path=file_path,
                language=symbol.language,
                start_line=actual_start,
                end_line=actual_end,
                content=content,
                source_hash=source_hash,
                chunking_strategy="ast_split",
                embedding_model=self.embedding_model,
                symbol_name=symbol.name,
                symbol_type=symbol.symbol_type,
                parent_symbol=symbol.parent_symbol,
                file_id=file_id,
            )
            chunks.append(chunk)
            part += 1

            if i + self.target_chunk_lines >= total_sym_lines:
                break

        return chunks

    def _chunk_uncovered_ranges(
        self,
        project_id: str,
        file_path: str,
        lines: List[str],
        covered_lines: set,
        language: str,
        source_hash: str,
        file_id: Optional[int],
    ) -> List[SemanticChunk]:
        """Chunks uncovered gaps (e.g. file headers, top-level constants) if significant."""
        chunks = []
        total = len(lines)
        gap_start = None

        for idx in range(1, total + 1):
            if idx not in covered_lines:
                if gap_start is None:
                    gap_start = idx
            else:
                if gap_start is not None:
                    gap_end = idx - 1
                    # Only chunk gaps with meaningful code (at least 3 non-empty lines)
                    gap_text_lines = [lines[l - 1] for l in range(gap_start, gap_end + 1)]
                    if sum(1 for l in gap_text_lines if l.strip()) >= 3:
                        chunks.extend(
                            self._line_range_chunks(
                                project_id=project_id,
                                file_path=file_path,
                                lines=lines,
                                range_start=gap_start,
                                range_end=gap_end,
                                language=language,
                                source_hash=source_hash,
                                file_id=file_id,
                            )
                        )
                    gap_start = None

        if gap_start is not None:
            gap_end = total
            gap_text_lines = [lines[l - 1] for l in range(gap_start, gap_end + 1)]
            if sum(1 for l in gap_text_lines if l.strip()) >= 3:
                chunks.extend(
                    self._line_range_chunks(
                        project_id=project_id,
                        file_path=file_path,
                        lines=lines,
                        range_start=gap_start,
                        range_end=gap_end,
                        language=language,
                        source_hash=source_hash,
                        file_id=file_id,
                    )
                )

        return chunks

    def _line_range_chunks(
        self,
        project_id: str,
        file_path: str,
        lines: List[str],
        range_start: int,
        range_end: int,
        language: str,
        source_hash: str,
        file_id: Optional[int],
    ) -> List[SemanticChunk]:
        chunks = []
        range_lines = lines[range_start - 1 : range_end]
        total = len(range_lines)
        step = max(1, self.target_chunk_lines - self.overlap_lines)

        for i in range(0, total, step):
            slice_lines = range_lines[i : i + self.target_chunk_lines]
            actual_start = range_start + i
            actual_end = min(range_end, actual_start + len(slice_lines) - 1)

            header = f"// File: {file_path} (Lines {actual_start}-{actual_end})\n"
            content = header + "\n".join(slice_lines)

            chunk = SemanticChunk.create(
                project_id=project_id,
                file_path=file_path,
                language=language,
                start_line=actual_start,
                end_line=actual_end,
                content=content,
                source_hash=source_hash,
                chunking_strategy="line_fallback",
                embedding_model=self.embedding_model,
                file_id=file_id,
            )
            chunks.append(chunk)

            if i + self.target_chunk_lines >= total:
                break

        return chunks

    def _line_fallback_chunks(
        self,
        project_id: str,
        file_path: str,
        lines: List[str],
        language: str,
        source_hash: str,
        file_id: Optional[int],
    ) -> List[SemanticChunk]:
        """Pure line-based sliding window chunking for unparsed files."""
        return self._line_range_chunks(
            project_id=project_id,
            file_path=file_path,
            lines=lines,
            range_start=1,
            range_end=len(lines),
            language=language,
            source_hash=source_hash,
            file_id=file_id,
        )
