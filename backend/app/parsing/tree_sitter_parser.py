import os
from typing import Optional
from app.parsing.language_registry import detect_language_from_path, is_language_supported
from app.parsing.parser_factory import ParserFactory
from app.parsing.symbol_extractor import SymbolExtractor
from app.parsing.parsing_models import FileParseResult


class TreeSitterParser:
    """Coordinates Tree-sitter parsing and symbol extraction across supported programming languages."""

    @classmethod
    def parse_source_code(
        cls,
        source_code: str,
        file_path: str,
        language: Optional[str] = None,
    ) -> FileParseResult:
        detected_lang = language or detect_language_from_path(file_path)
        total_lines = len(source_code.splitlines()) or 1

        if not detected_lang or not is_language_supported(detected_lang):
            return FileParseResult(
                file_path=file_path,
                language=detected_lang or "unknown",
                total_lines=total_lines,
                symbols=[],
                parse_status="UNSUPPORTED",
                error_message=f"Language '{detected_lang}' is not supported for AST parsing.",
            )

        parser = ParserFactory.create_parser(detected_lang)
        if not parser:
            return FileParseResult(
                file_path=file_path,
                language=detected_lang,
                total_lines=total_lines,
                symbols=[],
                parse_status="FAILED",
                error_message=f"Could not initialize Tree-sitter grammar for '{detected_lang}'.",
            )

        try:
            source_bytes = source_code.encode("utf-8")
            tree = parser.parse(source_bytes)
            has_error = tree.root_node.has_error

            symbols = SymbolExtractor.extract_symbols(
                root_node=tree.root_node,
                source_code=source_code,
                language=detected_lang,
                file_path=file_path,
            )

            status = "PARTIAL_ERROR" if (has_error and symbols) else ("FAILED" if (has_error and not symbols) else "PARSED")

            return FileParseResult(
                file_path=file_path,
                language=detected_lang,
                total_lines=total_lines,
                symbols=symbols,
                parse_status=status,
                has_syntax_errors=has_error,
            )
        except Exception as e:
            return FileParseResult(
                file_path=file_path,
                language=detected_lang,
                total_lines=total_lines,
                symbols=[],
                parse_status="FAILED",
                error_message=f"Parsing error: {str(e)}",
                has_syntax_errors=True,
            )

    @classmethod
    def parse_file(cls, absolute_file_path: str, relative_file_path: str) -> FileParseResult:
        """Reads file from disk and performs AST parsing."""
        if not os.path.isfile(absolute_file_path):
            return FileParseResult(
                file_path=relative_file_path,
                language="unknown",
                total_lines=0,
                symbols=[],
                parse_status="FAILED",
                error_message="File does not exist on disk.",
            )

        # Enforce 10 MB single file limit for AST parser
        file_size = os.path.getsize(absolute_file_path)
        if file_size > 10 * 1024 * 1024:
            return FileParseResult(
                file_path=relative_file_path,
                language="unknown",
                total_lines=0,
                symbols=[],
                parse_status="FAILED",
                error_message="File exceeds 10 MB AST parsing limit.",
            )

        try:
            with open(absolute_file_path, "r", encoding="utf-8", errors="replace") as f:
                content = f.read()
            return cls.parse_source_code(source_code=content, file_path=relative_file_path)
        except Exception as e:
            return FileParseResult(
                file_path=relative_file_path,
                language="unknown",
                total_lines=0,
                symbols=[],
                parse_status="FAILED",
                error_message=f"Failed to read file: {str(e)}",
            )
