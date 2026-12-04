import re
import logging
from typing import List, Dict, Set, Optional
from app.rag.rag_models import RetrievedChunk, SourceCitation, ContextPackage

logger = logging.getLogger("codementor.rag.citation_service")


class CitationService:
    """Parses, validates, and resolves source code citations from model responses."""

    def extract_and_validate_citations(
        self,
        response_text: str,
        context_package: ContextPackage,
    ) -> List[SourceCitation]:
        """
        Parses citation references from LLM answer, validates against provided context,
        and constructs structured clickable citation objects.
        """
        if not response_text or not context_package.sources:
            return []

        # Map context_id to RetrievedChunk
        source_map: Dict[int, RetrievedChunk] = {
            src.context_id: src for src in context_package.sources
        }

        # Regex for citation formats: [Source 1], [Source 2], [1], [2], Source [1]
        raw_matches = re.findall(r"\[(?:Source\s+)?(\d+)\]", response_text, re.IGNORECASE)

        cited_ids: Set[int] = set()
        for match in raw_matches:
            try:
                cid = int(match)
                if cid in source_map:
                    cited_ids.add(cid)
                else:
                    logger.warning(
                        f"Model generated hallucinated citation ID '[Source {cid}]' not present in context (1-{len(source_map)})."
                    )
            except ValueError:
                pass

        # If model did not emit explicit [Source X] tokens, check if file paths in context were mentioned directly
        if not cited_ids:
            for cid, src in source_map.items():
                # Check basename or relative path in response
                basename = src.file_path.split("/")[-1]
                if src.file_path in response_text or (len(basename) > 4 and basename in response_text):
                    cited_ids.add(cid)

        # Build verified citations
        citations: List[SourceCitation] = []
        seen_ranges: Set[str] = set()

        for cid in sorted(cited_ids):
            chunk = source_map[cid]
            key = f"{chunk.file_path}:{chunk.start_line}-{chunk.end_line}"
            if key in seen_ranges:
                continue
            seen_ranges.add(key)

            # Generate short code preview (first 4 lines)
            preview_lines = [line for line in chunk.source_content.splitlines() if line.strip()][:4]
            preview = "\n".join(preview_lines)
            if len(chunk.source_content.splitlines()) > 4:
                preview += "\n..."

            citations.append(
                SourceCitation(
                    citation_id=chunk.context_id,
                    file_path=chunk.file_path,
                    start_line=chunk.start_line,
                    end_line=chunk.end_line,
                    symbol_name=chunk.primary_symbol,
                    symbol_type=chunk.symbol_type,
                    language=chunk.language,
                    code_preview=preview,
                )
            )

        return citations
