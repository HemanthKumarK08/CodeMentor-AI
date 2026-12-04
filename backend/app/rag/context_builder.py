import logging
from typing import List
from app.core.config import settings
from app.rag.rag_models import RetrievedChunk, ContextPackage

logger = logging.getLogger("codementor.rag.context_builder")


class ContextBuilder:
    """Assembles and formats verified source code chunks into an LLM context payload with size limits."""

    def __init__(
        self,
        max_context_chars: int = settings.RAG_MAX_CONTEXT_CHARS,
        max_chunk_chars: int = settings.RAG_MAX_CHARS_PER_CHUNK,
    ):
        self.max_context_chars = max_context_chars
        self.max_chunk_chars = max_chunk_chars

    def build_context_package(
        self,
        project_id: str,
        project_name: str,
        question: str,
        sources: List[RetrievedChunk],
    ) -> ContextPackage:
        """Formats sources into a structured string while respecting context limits."""
        if not sources:
            return ContextPackage(
                project_id=project_id,
                project_name=project_name,
                question=question,
                sources=[],
                formatted_context_str="NO_RELEVANT_CODE_FOUND",
                has_sufficient_evidence=False,
                total_chars=0,
                estimated_tokens=0,
            )

        formatted_sections: List[str] = []
        total_chars = 0
        used_sources: List[RetrievedChunk] = []

        for chunk in sources:
            content = chunk.source_content
            # Truncate overly long chunk content safely if necessary
            if len(content) > self.max_chunk_chars:
                content = content[: self.max_chunk_chars] + "\n... [truncated for context length] ...\n"

            symbol_info = ""
            if chunk.primary_symbol:
                symbol_info = f"\nSymbol: {chunk.primary_symbol} ({chunk.symbol_type or 'declaration'})"

            section = (
                f"--- SOURCE [{chunk.context_id}] ---\n"
                f"File: {chunk.file_path} (Lines {chunk.start_line}-{chunk.end_line}){symbol_info}\n"
                f"Language: {chunk.language}\n"
                f"```{chunk.language}\n"
                f"{content.strip()}\n"
                f"```\n"
            )

            if total_chars + len(section) > self.max_context_chars and len(formatted_sections) > 0:
                logger.info(
                    f"Context char limit ({self.max_context_chars}) reached. Stopping context assembly at {len(formatted_sections)} chunks."
                )
                break

            formatted_sections.append(section)
            total_chars += len(section)
            used_sources.append(chunk)

        full_context_str = "\n".join(formatted_sections)
        estimated_tokens = total_chars // 4

        return ContextPackage(
            project_id=project_id,
            project_name=project_name,
            question=question,
            sources=used_sources,
            formatted_context_str=full_context_str,
            has_sufficient_evidence=True,
            total_chars=total_chars,
            estimated_tokens=estimated_tokens,
        )
