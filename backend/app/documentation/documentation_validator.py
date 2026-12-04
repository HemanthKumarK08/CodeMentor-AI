import re
from typing import List, Dict, Any, Tuple
from app.debugger.citation_validator import CitationValidator
from app.documentation.documentation_schemas import CitationItem


class DocumentationValidator:
    """Validates technical claims, citations, file boundaries, and Markdown/Mermaid syntax."""

    @classmethod
    def validate_document(
        cls,
        project_root: str,
        content_markdown: str,
        known_files: List[str],
        known_symbols: List[str],
    ) -> Tuple[float, List[CitationItem], List[str]]:
        """Analyzes generated documentation for accuracy, valid citations, and syntax formatting.
        
        Returns:
            Tuple[float, List[CitationItem], List[str]]: (confidence_score, verified_citations, warnings)
        """
        warnings: List[str] = []
        verified_citations: List[CitationItem] = []

        if not content_markdown or not content_markdown.strip():
            return 0.0, [], ["Documentation content is empty."]

        # 1. Extract file:line citation references like [src/main/Main.java:10-25] or `src/main/Main.java:10`
        citation_matches = re.findall(r"\[([a-zA-Z0-9_\-\./\\]+\.[a-zA-Z0-9]+):(\d+)(?:-(\d+))?\]", content_markdown)
        for match in citation_matches:
            file_path, start_s, end_s = match
            start_l = int(start_s)
            end_l = int(end_s) if end_s else start_l

            from app.debugger.debugger_schemas import CitationRef
            is_valid, validated, reason = CitationValidator.validate_citation(
                project_root,
                CitationRef(file_path=file_path, start_line=start_l, end_line=end_l),
            )
            if is_valid and validated:
                verified_citations.append(
                    CitationItem(
                        file_path=validated.file_path,
                        start_line=validated.start_line,
                        end_line=validated.end_line,
                    )
                )
            else:
                warnings.append(f"Invalid or unverified citation: `{file_path}:{start_l}` ({reason})")

        # 2. Markdown syntax check (unclosed code fences)
        fence_count = len(re.findall(r"^```", content_markdown, re.MULTILINE))
        if fence_count % 2 != 0:
            warnings.append("Unclosed Markdown code fence detected.")

        # 3. Mermaid block validation
        mermaid_blocks = re.findall(r"```mermaid\n(.*?)\n```", content_markdown, re.DOTALL)
        for block in mermaid_blocks:
            lines = [l.strip() for l in block.splitlines() if l.strip()]
            if not lines:
                warnings.append("Empty Mermaid diagram block detected.")
            elif not any(lines[0].startswith(kw) for kw in ("graph", "flowchart", "sequenceDiagram", "classDiagram", "erDiagram", "stateDiagram")):
                warnings.append(f"Potentially invalid Mermaid diagram declaration: `{lines[0]}`")

        # 4. Check for user confirmation markers
        confirmation_tags = re.findall(r"\[Requires User Confirmation:?.*?\]", content_markdown, re.IGNORECASE)
        for tag in confirmation_tags:
            warnings.append(f"Unverified parameter noted: {tag}")

        # Compute confidence score
        base_score = 0.95
        if warnings:
            deduction = min(0.35, len(warnings) * 0.05)
            base_score = max(0.50, base_score - deduction)

        return round(base_score, 2), verified_citations, warnings
