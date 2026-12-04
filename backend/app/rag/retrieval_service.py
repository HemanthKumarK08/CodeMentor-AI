import os
import re
import logging
from typing import List, Dict, Any, Optional, Set
from sqlalchemy.orm import Session
from sqlalchemy import or_, func

from app.core.config import settings
from app.indexing.chroma_service import ChromaService
from app.models.project import Project
from app.models.repository_file import RepositoryFile
from app.models.repository_symbol import RepositorySymbol
from app.models.code_chunk import CodeChunk
from app.rag.rag_models import RetrievedChunk
from app.rag.query_processor import ProcessedQuery
from app.rag.source_verifier import SourceVerifier, SourceVerificationError

logger = logging.getLogger("codementor.rag.retrieval")


class RetrievalService:
    """Hybrid code retrieval combining ChromaDB semantic vector search and MySQL exact AST symbol lookup."""

    def __init__(self, db: Session, chroma_service: Optional[ChromaService] = None):
        self.db = db
        self.chroma = chroma_service or ChromaService()

    def retrieve(
        self,
        project: Project,
        processed_query: ProcessedQuery,
        top_k: Optional[int] = None,
        min_similarity: Optional[float] = None,
    ) -> List[RetrievedChunk]:
        """Executes hybrid retrieval, deduplication, and source verification."""
        k = top_k or settings.RAG_TOP_K
        min_sim = min_similarity if min_similarity is not None else settings.RAG_MIN_SIMILARITY_SCORE

        verifier = SourceVerifier(project.local_path)
        candidates: List[RetrievedChunk] = []

        # 0. Intent-Routed Retrieval
        if processed_query.query_intent == "PROJECT_OVERVIEW":
            overview_chunks = self._lookup_project_overview_chunks(project.id, verifier)
            candidates.extend(overview_chunks)
        elif processed_query.query_intent == "ENTRY_POINT":
            entry_chunks = self._lookup_entry_point_chunks(project.id, verifier)
            candidates.extend(entry_chunks)
        elif processed_query.query_intent == "GENERAL" and not processed_query.extracted_identifiers and not processed_query.extracted_paths:
            # High-level open questions without specific entity filters benefit from foundational overview context
            overview_chunks = self._lookup_project_overview_chunks(project.id, verifier)
            candidates.extend(overview_chunks[:2])

        # 0.05 Database intent routing (Word-bounded)
        if re.search(r"\b(?:database|db|sql|sqlite|mysql|postgres|mongodb|schema|tables?|persistent\s+storage|persistence)\b", processed_query.clean_query, re.IGNORECASE):
            db_chunks = self._lookup_database_chunks(project.id, verifier)
            candidates.extend(db_chunks)

        # 0.1 Language-specific chunks
        if getattr(processed_query, "extracted_languages", None):
            lang_chunks = self._lookup_language_chunks(project.id, processed_query.extracted_languages, verifier)
            candidates.extend(lang_chunks)

        # 1. Exact AST Symbol Lookup (MySQL)
        symbol_chunks = self._lookup_exact_symbols(project.id, processed_query.extracted_identifiers, verifier)
        candidates.extend(symbol_chunks)

        # 2. File Path Targeted Lookup (MySQL)
        path_chunks = self._lookup_path_matches(project.id, processed_query.extracted_paths, verifier)
        candidates.extend(path_chunks)

        # 3. ChromaDB Semantic Vector Retrieval
        if processed_query.query_embedding:
            vector_chunks = self._retrieve_semantic_vectors(
                project.id,
                processed_query.query_embedding,
                top_k=k * 2,  # Retrieve candidate pool for filtering
                min_similarity=min_sim,
                verifier=verifier,
            )
            candidates.extend(vector_chunks)

        # 4. Deduplicate and Merge Overlapping Chunks
        deduped = self._deduplicate_and_diversify(candidates, max_chunks_per_file=4)

        # 5. Assign 1-based sequential Context IDs
        final_sources: List[RetrievedChunk] = []
        for idx, chunk in enumerate(deduped[:k], start=1):
            chunk.context_id = idx
            final_sources.append(chunk)

        logger.info(
            f"Retrieval complete for project '{project.id}': {len(final_sources)} verified chunks selected "
            f"(intent: {processed_query.query_intent}, {len(symbol_chunks)} symbol matches, {len(path_chunks)} path matches, "
            f"out of {len(candidates)} total candidates)."
        )

        return final_sources

    def _lookup_project_overview_chunks(
        self,
        project_id: str,
        verifier: SourceVerifier,
    ) -> List[RetrievedChunk]:
        """Finds foundational architecture files (README, entry point, main orchestrator) for project overview."""
        chunks: List[RetrievedChunk] = []

        # 1. Look for README
        readme_files = self.db.query(RepositoryFile).filter(
            RepositoryFile.project_id == project_id,
            RepositoryFile.file_path.ilike("%readme%"),
        ).limit(1).all()
        for rf in readme_files:
            try:
                snip, s, e = verifier.verify_and_extract_slice(rf.file_path, 1, min(100, rf.line_count or 100))
                if snip.strip():
                    chunks.append(RetrievedChunk(
                        context_id=0,
                        chunk_id=f"overview_readme_{rf.id}",
                        file_path=rf.file_path,
                        start_line=s,
                        end_line=e,
                        language=rf.language or "markdown",
                        primary_symbol="README",
                        symbol_type="documentation",
                        source_content=snip,
                        similarity_score=1.0,
                        retrieval_method="overview",
                    ))
            except Exception:
                pass

        # 2. Look for entry points (e.g. Main.java, main.py, server.py, index.ts, app.py)
        entry_patterns = ["%Main.java", "%main.py", "%server.py", "%index.ts", "%app.py", "%App.java", "%App.tsx"]
        entry_files = self.db.query(RepositoryFile).filter(
            RepositoryFile.project_id == project_id,
            or_(*[RepositoryFile.file_path.ilike(pat) for pat in entry_patterns])
        ).limit(2).all()
        for ef in entry_files:
            try:
                snip, s, e = verifier.verify_and_extract_slice(ef.file_path, 1, min(60, ef.line_count or 60))
                if snip.strip():
                    chunks.append(RetrievedChunk(
                        context_id=0,
                        chunk_id=f"overview_entry_{ef.id}",
                        file_path=ef.file_path,
                        start_line=s,
                        end_line=e,
                        language=ef.language or "java",
                        primary_symbol="Main",
                        symbol_type="entry_point",
                        source_content=snip,
                        similarity_score=0.98,
                        retrieval_method="overview",
                    ))
            except Exception:
                pass

        # 3. Look for core orchestrator/engine/ui files (e.g. main, controller, service, engine, etc.)
        core_patterns = ["%main%", "%app%", "%Controller%", "%Service%", "%Engine%", "%Manager%", "%Model%"]
        core_files = self.db.query(RepositoryFile).filter(
            RepositoryFile.project_id == project_id,
            or_(*[RepositoryFile.file_path.ilike(pat) for pat in core_patterns])
        ).limit(3).all()
        for cf in core_files:
            try:
                snip, s, e = verifier.verify_and_extract_slice(cf.file_path, 1, min(80, cf.line_count or 80))
                if snip.strip():
                    chunks.append(RetrievedChunk(
                        context_id=0,
                        chunk_id=f"overview_core_{cf.id}",
                        file_path=cf.file_path,
                        start_line=s,
                        end_line=e,
                        language=cf.language or "plaintext",
                        primary_symbol=os.path.splitext(os.path.basename(cf.file_path))[0],
                        symbol_type="core_component",
                        source_content=snip,
                        similarity_score=0.95,
                        retrieval_method="overview",
                    ))
            except Exception:
                pass

        return chunks

    def _lookup_entry_point_chunks(
        self,
        project_id: str,
        verifier: SourceVerifier,
    ) -> List[RetrievedChunk]:
        """Finds application entry point files and symbols (main methods, startup flow)."""
        chunks: List[RetrievedChunk] = []

        main_symbols = self.db.query(
            RepositorySymbol,
            RepositoryFile.file_path,
        ).join(
            RepositoryFile,
            RepositorySymbol.repository_file_id == RepositoryFile.id,
        ).filter(
            RepositorySymbol.project_id == project_id,
            or_(
                RepositorySymbol.symbol_name == "main",
                RepositorySymbol.symbol_name == "run",
                RepositorySymbol.symbol_name == "start",
            )
        ).limit(10).all()

        # Prioritize primary entry points (e.g. Main.main, Main.java, main.py, server.py) over utilities
        def entry_sort_key(item):
            sym, fpath = item
            score = 0
            fpath_lower = fpath.lower()
            if "src/main/main.java" in fpath_lower or "main.py" in fpath_lower or "server.py" in fpath_lower:
                score += 20
            elif "main.java" in fpath_lower or "app.java" in fpath_lower:
                score += 15
            if getattr(sym, "parent_symbol", "") in ("Main", "App", "Server"):
                score += 10
            if getattr(sym, "symbol_name", "") == "main":
                score += 5
            if "utils" in fpath_lower or "generator" in fpath_lower or "test" in fpath_lower:
                score -= 10
            return score

        sorted_symbols = sorted(main_symbols, key=entry_sort_key, reverse=True)

        for sym, file_path in sorted_symbols:
            try:
                snip, s, e = verifier.verify_and_extract_slice(
                    relative_path=file_path,
                    start_line=max(1, sym.start_line - 2),
                    end_line=sym.end_line + 5,
                )
                if snip.strip():
                    chunks.append(RetrievedChunk(
                        context_id=0,
                        chunk_id=f"entry_{sym.id}",
                        file_path=file_path,
                        start_line=s,
                        end_line=e,
                        language=sym.language,
                        primary_symbol=f"{sym.parent_symbol}.{sym.symbol_name}" if sym.parent_symbol else sym.symbol_name,
                        symbol_type="entry_point",
                        source_content=snip,
                        similarity_score=1.0,
                        retrieval_method="entry_point",
                    ))
            except Exception:
                pass

        # If no entry point symbols found, check for files like Main.java or main.py
        if not chunks:
            main_files = self.db.query(RepositoryFile).filter(
                RepositoryFile.project_id == project_id,
                or_(
                    RepositoryFile.file_path.ilike("%Main.java"),
                    RepositoryFile.file_path.ilike("%main.py"),
                    RepositoryFile.file_path.ilike("%server.py"),
                )
            ).limit(2).all()
            for mf in main_files:
                try:
                    snip, s, e = verifier.verify_and_extract_slice(mf.file_path, 1, min(40, mf.line_count or 40))
                    if snip.strip():
                        chunks.append(RetrievedChunk(
                            context_id=0,
                            chunk_id=f"entry_file_{mf.id}",
                            file_path=mf.file_path,
                            start_line=s,
                            end_line=e,
                            language=mf.language or "plaintext",
                            primary_symbol="main",
                            symbol_type="entry_point",
                            source_content=snip,
                            similarity_score=0.99,
                            retrieval_method="entry_point",
                        ))
                except Exception:
                    pass

        return chunks

    def _lookup_database_chunks(
        self,
        project_id: str,
        verifier: SourceVerifier,
    ) -> List[RetrievedChunk]:
        """Finds database and persistent storage files and schemas."""
        chunks: List[RetrievedChunk] = []
        db_patterns = ["%database%", "%db.py", "%db.java", "%schema%", "%models.py", "%ScoreManager%", "%storage%"]
        db_files = self.db.query(RepositoryFile).filter(
            RepositoryFile.project_id == project_id,
            or_(*[RepositoryFile.file_path.ilike(pat) for pat in db_patterns])
        ).limit(3).all()

        for df in db_files:
            try:
                snip, s, e = verifier.verify_and_extract_slice(df.file_path, 1, min(80, df.line_count or 80))
                if snip.strip():
                    chunks.append(RetrievedChunk(
                        context_id=0,
                        chunk_id=f"db_{df.id}",
                        file_path=df.file_path,
                        start_line=s,
                        end_line=e,
                        language=df.language or "plaintext",
                        primary_symbol=os.path.splitext(os.path.basename(df.file_path))[0],
                        symbol_type="database_component",
                        source_content=snip,
                        similarity_score=0.97,
                        retrieval_method="database_routing",
                    ))
            except Exception:
                pass
        return chunks

    def _lookup_language_chunks(
        self,
        project_id: str,
        languages: List[str],
        verifier: SourceVerifier,
    ) -> List[RetrievedChunk]:
        """Finds files and chunks matching explicitly requested programming languages."""
        chunks: List[RetrievedChunk] = []
        for lang in languages[:2]:
            matching_files = self.db.query(RepositoryFile).filter(
                RepositoryFile.project_id == project_id,
                RepositoryFile.language.ilike(f"%{lang}%"),
            ).limit(3).all()

            for f in matching_files:
                try:
                    snip, s, e = verifier.verify_and_extract_slice(
                        relative_path=f.file_path,
                        start_line=1,
                        end_line=min(60, f.line_count or 60),
                    )
                    if snip.strip():
                        chunks.append(
                            RetrievedChunk(
                                context_id=0,
                                chunk_id=f"lang_{f.id}",
                                file_path=f.file_path,
                                start_line=s,
                                end_line=e,
                                language=f.language or lang,
                                primary_symbol=os.path.basename(f.file_path),
                                symbol_type="source_file",
                                source_content=snip,
                                similarity_score=0.96,
                                retrieval_method="language_filter",
                            )
                        )
                except Exception:
                    pass
        return chunks

    def _lookup_exact_symbols(
        self,
        project_id: str,
        identifiers: List[str],
        verifier: SourceVerifier,
    ) -> List[RetrievedChunk]:
        """Finds chunks containing exact AST symbols matched from the query."""
        if not identifiers:
            return []

        chunks: List[RetrievedChunk] = []
        clean_idents = [ident.strip() for ident in identifiers if len(ident.strip()) >= 2]
        if not clean_idents:
            return []

        # Query repository_symbols table with join to repository_files
        symbols_query = self.db.query(
            RepositorySymbol,
            RepositoryFile.file_path,
        ).join(
            RepositoryFile,
            RepositorySymbol.repository_file_id == RepositoryFile.id,
        ).filter(
            RepositorySymbol.project_id == project_id,
            or_(*[RepositorySymbol.symbol_name.ilike(f"%{ident}%") for ident in clean_idents[:5]]),
        ).limit(10).all()

        for sym, file_path in symbols_query:
            try:
                # Add context padding around symbol (e.g. 2 lines before, 5 lines after)
                start_l = max(1, sym.start_line - 2)
                end_l = sym.end_line + 5

                snippet, clamped_start, clamped_end = verifier.verify_and_extract_slice(
                    relative_path=file_path,
                    start_line=start_l,
                    end_line=end_l,
                )

                if snippet.strip():
                    chunks.append(
                        RetrievedChunk(
                            context_id=0,
                            chunk_id=f"sym_{sym.id}",
                            file_path=file_path,
                            start_line=clamped_start,
                            end_line=clamped_end,
                            language=sym.language,
                            primary_symbol=sym.symbol_name,
                            symbol_type=sym.symbol_type,
                            source_content=snippet,
                            similarity_score=1.0,  # Exact symbol match gives top confidence
                            retrieval_method="symbol_exact",
                        )
                    )
            except SourceVerificationError as e:
                logger.debug(f"Symbol source verification skipped: {e}")

        return chunks

    def _lookup_path_matches(
        self,
        project_id: str,
        paths: List[str],
        verifier: SourceVerifier,
    ) -> List[RetrievedChunk]:
        """Retrieves chunks from files explicitly referenced in the user query."""
        if not paths:
            return []

        chunks: List[RetrievedChunk] = []
        for p in paths[:3]:
            files = self.db.query(RepositoryFile).filter(
                RepositoryFile.project_id == project_id,
                RepositoryFile.file_path.ilike(f"%{p}%"),
            ).limit(2).all()

            for f in files:
                try:
                    # Extract beginning section of referenced file
                    snippet, clamped_start, clamped_end = verifier.verify_and_extract_slice(
                        relative_path=f.file_path,
                        start_line=1,
                        end_line=min(100, getattr(f, "line_count", 100) or 100),
                    )
                    if snippet.strip():
                        chunks.append(
                            RetrievedChunk(
                                context_id=0,
                                chunk_id=f"file_{f.id}",
                                file_path=f.file_path,
                                start_line=clamped_start,
                                end_line=clamped_end,
                                language=f.language or "plaintext",
                                primary_symbol=None,
                                symbol_type="file_header",
                                source_content=snippet,
                                similarity_score=0.9,
                                retrieval_method="file_path",
                            )
                        )
                except SourceVerificationError:
                    pass

        return chunks

    def _retrieve_semantic_vectors(
        self,
        project_id: str,
        query_embedding: List[float],
        top_k: int,
        min_similarity: float,
        verifier: SourceVerifier,
    ) -> List[RetrievedChunk]:
        """Queries ChromaDB and verifies source disk contents."""
        raw_matches = self.chroma.query_similar_chunks(
            project_id=project_id,
            query_embedding=query_embedding,
            n_results=top_k,
        )

        chunks: List[RetrievedChunk] = []
        for match in raw_matches:
            meta = match.get("metadata", {})
            file_path = meta.get("file_path")
            start_line = meta.get("start_line", 1)
            end_line = meta.get("end_line", 100)
            language = meta.get("language", "plaintext")
            primary_symbol = meta.get("primary_symbol")
            symbol_type = meta.get("symbol_type")
            chunk_hash = meta.get("chunk_hash")
            distance = match.get("distance", 1.0)

            # Cosine similarity calculation from distance
            similarity = max(0.0, min(1.0, 1.0 - (distance / 2.0)))

            if similarity < min_similarity:
                continue

            if not file_path:
                continue

            try:
                snippet, clamped_start, clamped_end = verifier.verify_and_extract_slice(
                    relative_path=file_path,
                    start_line=start_line,
                    end_line=end_line,
                    expected_hash=chunk_hash,
                )

                if snippet.strip():
                    chunks.append(
                        RetrievedChunk(
                            context_id=0,
                            chunk_id=match["chunk_id"],
                            file_path=file_path,
                            start_line=clamped_start,
                            end_line=clamped_end,
                            language=language,
                            primary_symbol=primary_symbol,
                            symbol_type=symbol_type,
                            source_content=snippet,
                            similarity_score=round(similarity, 4),
                            retrieval_method="semantic",
                        )
                    )
            except SourceVerificationError as e:
                logger.debug(f"ChromaDB chunk skipped during verification: {e}")

        return chunks

    def _deduplicate_and_diversify(
        self,
        chunks: List[RetrievedChunk],
        max_chunks_per_file: int = 4,
    ) -> List[RetrievedChunk]:
        """Deduplicates overlapping line ranges within the same file and enforces file diversity."""
        # Sort by similarity score descending
        sorted_chunks = sorted(chunks, key=lambda c: c.similarity_score, reverse=True)

        selected: List[RetrievedChunk] = []
        file_counts: Dict[str, int] = {}

        for chunk in sorted_chunks:
            # Check file diversity limit
            curr_count = file_counts.get(chunk.file_path, 0)
            if curr_count >= max_chunks_per_file:
                continue

            # Check overlap against already selected chunks in the same file
            is_overlap = False
            for existing in selected:
                if existing.file_path == chunk.file_path:
                    overlap_start = max(existing.start_line, chunk.start_line)
                    overlap_end = min(existing.end_line, chunk.end_line)
                    if overlap_end >= overlap_start:
                        overlap_lines = overlap_end - overlap_start + 1
                        chunk_lines = chunk.end_line - chunk.start_line + 1
                        if (overlap_lines / max(1, chunk_lines)) > 0.4:
                            is_overlap = True
                            break

            if not is_overlap:
                selected.append(chunk)
                file_counts[chunk.file_path] = curr_count + 1

        return selected
