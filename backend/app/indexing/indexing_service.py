import os
import threading
import logging
from datetime import datetime
from typing import Dict, Any, Optional, List
from sqlalchemy.orm import Session
from sqlalchemy import func

from app.core.config import settings
from app.models.project import Project
from app.models.repository_file import RepositoryFile
from app.models.repository_symbol import RepositorySymbol
from app.models.code_chunk import CodeChunk
from app.models.indexing_job import IndexingJob
from app.parsing.tree_sitter_parser import TreeSitterParser
from app.indexing.chunking_service import ChunkingService
from app.indexing.embedding_service import EmbeddingService
from app.indexing.chroma_service import ChromaService
from app.security.path_guard import safe_join
from app.repository.file_scanner import is_os_metadata, is_appledouble_file, is_binary_content

logger = logging.getLogger("codementor.indexing.service")


class IndexingService:
    """Orchestrates AST parsing, semantic chunking, local vector embedding, and ChromaDB persistence."""

    _active_project_locks: Dict[str, threading.Lock] = {}
    _locks_guard = threading.Lock()

    def __init__(
        self,
        db: Session,
        chroma_service: Optional[ChromaService] = None,
        embedding_service: Optional[EmbeddingService] = None,
        chunking_service: Optional[ChunkingService] = None,
    ):
        self.db = db
        self.chroma_service = chroma_service or ChromaService()
        self.embedding_service = embedding_service or EmbeddingService.get_instance()
        self.chunking_service = chunking_service or ChunkingService(
            target_chunk_lines=settings.TARGET_CHUNK_LINES,
            max_chunk_lines=settings.MAX_CHUNK_LINES,
            overlap_lines=settings.OVERLAP_LINES,
            embedding_model=settings.EMBEDDING_MODEL_NAME,
        )

    @classmethod
    def _get_project_lock(cls, project_id: str) -> threading.Lock:
        with cls._locks_guard:
            if project_id not in cls._active_project_locks:
                cls._active_project_locks[project_id] = threading.Lock()
            return cls._active_project_locks[project_id]

    def create_indexing_job(self, project: Project, user_id: int) -> IndexingJob:
        """Initializes a new indexing job record in MySQL."""
        total_files = self.db.query(func.count(RepositoryFile.id)).filter(
            RepositoryFile.project_id == project.id
        ).scalar() or 0

        job = IndexingJob(
            project_id=project.id,
            user_id=user_id,
            status="PENDING",
            progress_percentage=0,
            current_stage="Queued for indexing",
            total_files=total_files,
            started_at=datetime.utcnow(),
        )
        self.db.add(job)
        self.db.commit()
        self.db.refresh(job)
        return job

    def run_indexing_pipeline(
        self,
        project_id: str,
        user_id: int,
        job_id: str,
        is_rebuild: bool = False,
    ) -> Dict[str, Any]:
        """Executes the end-to-end AST extraction and vector embedding pipeline."""
        lock = self._get_project_lock(project_id)
        if not lock.acquire(blocking=False):
            logger.warning(f"Indexing already in progress for project {project_id}.")
            return {"status": "SKIPPED", "reason": "Another indexing job is currently running."}

        job = self.db.query(IndexingJob).filter(IndexingJob.id == job_id).first()
        project = self.db.query(Project).filter(Project.id == project_id).first()

        if not job or not project:
            lock.release()
            return {"status": "ERROR", "reason": "Project or job record not found."}

        try:
            logger.info(f"Starting indexing pipeline for project {project_id} (job {job_id}, rebuild={is_rebuild})...")
            job.status = "PARSING"
            job.current_stage = "Scanning files and resolving AST syntax trees"
            job.progress_percentage = 10
            self.db.commit()

            if is_rebuild:
                self._reset_project_index_data(project_id)

            # Query files cataloged in Phase 2
            files = self.db.query(RepositoryFile).filter(
                RepositoryFile.project_id == project_id
            ).all()

            job.total_files = len(files)
            processed_count = 0
            skipped_count = 0
            failed_count = 0
            total_new_symbols = 0
            total_new_chunks = 0

            # Step 1: Process each file incrementally
            for idx, file_record in enumerate(files):
                rel_path = file_record.file_path
                fname = file_record.file_name

                # Skip OS metadata files (__MACOSX, .DS_Store, ._*)
                if is_os_metadata(fname, rel_path):
                    logger.info(f"Skipping OS metadata file from indexing: {rel_path}")
                    skipped_count += 1
                    file_record.index_status = "SKIPPED"
                    file_record.parse_status = "SKIPPED"
                    file_record.parse_error = "Excluded operating system metadata"
                    continue

                # Check if file has changed since last indexing
                if not is_rebuild and file_record.last_indexed_hash == file_record.sha256_hash and file_record.index_status == "INDEXED":
                    # Unchanged file: skip re-embedding
                    skipped_count += 1
                    continue

                # Safely resolve absolute path inside project vault
                try:
                    abs_path = safe_join(project.local_path, rel_path)
                except Exception as e:
                    logger.warning(f"Path safety guard rejected {rel_path}: {e}")
                    failed_count += 1
                    file_record.parse_status = "FAILED"
                    file_record.parse_error = f"Path safety rejection: {e}"
                    file_record.index_status = "FAILED"
                    continue

                if not os.path.isfile(abs_path):
                    failed_count += 1
                    file_record.parse_status = "FAILED"
                    file_record.parse_error = "File missing from disk vault"
                    file_record.index_status = "FAILED"
                    continue

                # Skip AppleDouble metadata and binary content
                if is_appledouble_file(abs_path) or is_binary_content(abs_path):
                    logger.info(f"Skipping binary/AppleDouble file from indexing: {rel_path}")
                    skipped_count += 1
                    file_record.index_status = "SKIPPED"
                    file_record.parse_status = "SKIPPED"
                    file_record.parse_error = "Binary or AppleDouble content excluded"
                    continue

                # Clean up existing symbols and chunks for this file if modified
                self._delete_file_index_data(project_id, file_record.id, rel_path)

                # Parse file with Tree-sitter
                parse_result = TreeSitterParser.parse_file(abs_path, rel_path)
                file_record.parse_status = parse_result.parse_status
                file_record.parse_error = parse_result.error_message

                # Save extracted symbols to MySQL
                saved_symbols: List[RepositorySymbol] = []
                for sym in parse_result.symbols:
                    db_sym = RepositorySymbol(
                        project_id=project_id,
                        repository_file_id=file_record.id,
                        symbol_name=sym.name,
                        symbol_type=sym.symbol_type,
                        language=sym.language,
                        parent_symbol=sym.parent_symbol,
                        start_line=sym.start_line,
                        end_line=sym.end_line,
                        symbol_hash=sym.symbol_hash,
                    )
                    self.db.add(db_sym)
                    saved_symbols.append(db_sym)

                self.db.flush()
                file_record.symbol_count = len(saved_symbols)
                total_new_symbols += len(saved_symbols)

                # Read source text for chunking
                try:
                    with open(abs_path, "r", encoding="utf-8", errors="replace") as f:
                        source_text = f.read()
                except Exception as e:
                    failed_count += 1
                    file_record.index_status = "FAILED"
                    continue

                # Generate semantic chunks
                chunks = self.chunking_service.chunk_file(
                    project_id=project_id,
                    file_path=rel_path,
                    source_code=source_text,
                    parse_result=parse_result,
                    file_id=file_record.id,
                )

                if not chunks:
                    file_record.index_status = "INDEXED"
                    file_record.last_indexed_hash = file_record.sha256_hash
                    file_record.chunk_count = 0
                    processed_count += 1
                    continue

                # Map chunks to symbols where available
                sym_map = {s.symbol_name: s.id for s in saved_symbols}
                for c in chunks:
                    if c.symbol_name and c.symbol_name in sym_map:
                        c.symbol_id = sym_map[c.symbol_name]

                # Step 2: Generate vector embeddings
                job.current_stage = f"Generating vector embeddings ({idx + 1}/{len(files)})"
                chunk_texts = [c.content for c in chunks]
                try:
                    embeddings = self.embedding_service.embed_texts(chunk_texts)
                except Exception as e:
                    logger.error(f"Embedding generation failed for {rel_path}: {e}")
                    failed_count += 1
                    file_record.index_status = "FAILED"
                    continue

                # Step 3: Persist to ChromaDB
                try:
                    self.chroma_service.upsert_chunks(
                        project_id=project_id,
                        chunks=chunks,
                        embeddings=embeddings,
                    )
                except Exception as e:
                    logger.error(f"ChromaDB upsert failed for {rel_path}: {e}")
                    failed_count += 1
                    file_record.index_status = "FAILED"
                    continue

                # Step 4: Persist chunk records to MySQL
                for c in chunks:
                    db_chunk = CodeChunk(
                        project_id=project_id,
                        repository_file_id=file_record.id,
                        symbol_id=c.symbol_id,
                        chunk_identifier=c.chunk_id,
                        chunk_hash=c.chunk_hash,
                        source_hash=c.source_hash,
                        start_line=c.start_line,
                        end_line=c.end_line,
                        chunking_strategy=c.chunking_strategy,
                        embedding_model=c.embedding_model,
                    )
                    self.db.add(db_chunk)

                file_record.chunk_count = len(chunks)
                file_record.index_status = "INDEXED"
                file_record.last_indexed_hash = file_record.sha256_hash
                total_new_chunks += len(chunks)
                processed_count += 1

                # Update incremental progress
                progress = int(10 + (idx + 1) / max(1, len(files)) * 80)
                job.progress_percentage = min(90, progress)
                job.processed_files = processed_count
                job.skipped_files = skipped_count
                job.failed_files = failed_count
                job.total_symbols = total_new_symbols
                job.total_chunks = total_new_chunks
                self.db.commit()

            # Finalize project index status
            total_symbols_in_db = self.db.query(func.count(RepositorySymbol.id)).filter(
                RepositorySymbol.project_id == project_id
            ).scalar() or 0

            total_chunks_in_db = self.db.query(func.count(CodeChunk.id)).filter(
                CodeChunk.project_id == project_id
            ).scalar() or 0

            if failed_count > 0 and processed_count == 0 and len(files) > 0:
                project.is_indexed = False
                job.status = "FAILED"
                job.error_message = f"All {failed_count} files failed AST extraction or embedding."
                job.current_stage = "Indexing failed"
            else:
                project.is_indexed = (processed_count > 0 or total_chunks_in_db > 0)
                project.indexed_at = datetime.utcnow()
                project.embedding_model = settings.EMBEDDING_MODEL_NAME
                project.total_symbols = total_symbols_in_db
                project.total_chunks = total_chunks_in_db

                job.status = "COMPLETED"
                job.progress_percentage = 100
                job.current_stage = "Indexing completed successfully"
                job.completed_at = datetime.utcnow()

            job.processed_files = processed_count
            job.skipped_files = skipped_count
            job.failed_files = failed_count
            job.total_symbols = total_symbols_in_db
            job.total_chunks = total_chunks_in_db
            self.db.commit()

            logger.info(
                f"Indexing completed for {project_id}: "
                f"{processed_count} processed, {skipped_count} skipped, {failed_count} failed, "
                f"{total_symbols_in_db} symbols, {total_chunks_in_db} chunks."
            )

            return {
                "status": job.status,
                "processed_files": processed_count,
                "skipped_files": skipped_count,
                "failed_files": failed_count,
                "total_symbols": total_symbols_in_db,
                "total_chunks": total_chunks_in_db,
            }

        except Exception as e:
            logger.error(f"Indexing job {job_id} encountered critical failure: {e}", exc_info=True)
            self.db.rollback()
            job.status = "FAILED"
            job.error_message = str(e)
            job.current_stage = "Indexing failed with error"
            self.db.commit()
            return {"status": "FAILED", "error": str(e)}

        finally:
            lock.release()

    def _delete_file_index_data(self, project_id: str, file_id: int, file_path: str):
        """Removes symbols and chunks for a modified or deleted file."""
        self.chroma_service.delete_file_chunks(project_id, file_path)
        self.db.query(CodeChunk).filter(CodeChunk.repository_file_id == file_id).delete(synchronize_session=False)
        self.db.query(RepositorySymbol).filter(RepositorySymbol.repository_file_id == file_id).delete(synchronize_session=False)

    def _reset_project_index_data(self, project_id: str):
        """Clears all vectors and metadata for a complete rebuild."""
        self.chroma_service.delete_project_collection(project_id)
        self.db.query(CodeChunk).filter(CodeChunk.project_id == project_id).delete(synchronize_session=False)
        self.db.query(RepositorySymbol).filter(RepositorySymbol.project_id == project_id).delete(synchronize_session=False)
        self.db.query(RepositoryFile).filter(RepositoryFile.project_id == project_id).update({
            "is_indexed": False,
            "last_indexed_hash": None,
            "index_status": "UNINDEXED",
            "symbol_count": 0,
            "chunk_count": 0,
        }, synchronize_session=False)
        self.db.commit()

    def delete_project_index(self, project_id: str):
        """Permanently removes all index data, symbols, and ChromaDB collections for a project."""
        self._reset_project_index_data(project_id)
        project = self.db.query(Project).filter(Project.id == project_id).first()
        if project:
            project.is_indexed = False
            project.indexed_at = None
