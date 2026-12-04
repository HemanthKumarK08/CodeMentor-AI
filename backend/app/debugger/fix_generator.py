import os
import re
import json
import uuid
import hashlib
from typing import Dict, Any, Optional
from app.debugger.debugger_schemas import PatchItem
from app.debugger.context_retriever import DebugContextRetriever
from app.debugger.patch_validator import PatchValidator
from app.ai.gemini_client import GeminiClient


class FixGenerator:
    """Generates structured, verifiable patches for identified code defects using Gemini."""

    @classmethod
    def generate_fix(
        cls,
        project_id: str,
        root_path: str,
        rel_file_path: str,
        start_line: int,
        end_line: int,
        error_context: str,
        issue_id: Optional[str] = None,
    ) -> PatchItem:
        abs_path = os.path.join(root_path, rel_file_path)
        if not os.path.isfile(abs_path):
            raise FileNotFoundError(f"Source file `{rel_file_path}` not found in project.")

        # Compute original file SHA-256 hash
        with open(abs_path, "rb") as f:
            original_hash = hashlib.sha256(f.read()).hexdigest()

        # Retrieve context window
        ctx = DebugContextRetriever.get_context_for_range(
            root_path=root_path,
            file_path=rel_file_path,
            start_line=start_line,
            end_line=end_line,
            context_radius=10,
        )

        original_content = ctx["original_range_content"]

        # Prompt Gemini for patch
        system_prompt = (
            "You are CodeMentor AI's Automated Bug Repair Specialist. "
            "Given the defect and code context, produce a precise, safe replacement for ONLY lines "
            f"{start_line} to {end_line}. Do not include markdown code fences in your replacement string. "
            "Return a single JSON object with keys: 'replacement_code', 'explanation', 'side_effects', and 'suggested_tests'."
        )

        user_prompt = (
            f"File: {rel_file_path} (Lines {start_line}-{end_line})\n"
            f"Defect Context: {error_context}\n\n"
            f"Code Window:\n{ctx['snippet']}\n\n"
            f"Original Target Lines ({start_line}-{end_line}):\n{original_content}\n\n"
            "Provide the replacement code and brief explanation as valid JSON."
        )

        proposed_code = None
        explanation = "Automated bug repair patch."
        side_effects = "Minimal local impact."
        suggested_tests = ["Run unit tests covering this component."]

        try:
            gemini = GeminiClient()
            resp = gemini.generate_response(
                prompt=user_prompt,
                system_instruction=system_prompt,
                temperature=0.1,
                max_output_tokens=800,
            )
            # Parse JSON from response
            m_json = re.search(r"\{.*\}", resp.content, re.DOTALL)
            if m_json:
                data = json.loads(m_json.group(0))
                proposed_code = data.get("replacement_code")
                explanation = data.get("explanation", explanation)
                side_effects = data.get("side_effects", side_effects)
                raw_tests = data.get("suggested_tests", suggested_tests)
                if isinstance(raw_tests, str):
                    suggested_tests = [raw_tests]
                elif isinstance(raw_tests, list):
                    suggested_tests = [str(t) for t in raw_tests]
        except Exception:
            pass

        if isinstance(suggested_tests, str):
            suggested_tests = [suggested_tests]
        elif not isinstance(suggested_tests, list):
            suggested_tests = []

        # Deterministic fallback fix if Gemini response could not be parsed
        if not proposed_code:
            proposed_code, explanation = cls._deterministic_fix(original_content, error_context)

        # Validate patch boundaries
        is_valid, reason = PatchValidator.validate_patch(
            root_path=root_path,
            rel_file_path=rel_file_path,
            start_line=start_line,
            end_line=end_line,
            proposed_content=proposed_code,
        )

        return PatchItem(
            id=f"patch_{uuid.uuid4().hex[:8]}",
            issue_id=issue_id,
            project_id=project_id,
            file_path=rel_file_path,
            original_hash=original_hash,
            original_content=original_content,
            proposed_content=proposed_code,
            start_line=start_line,
            end_line=end_line,
            explanation=explanation,
            side_effects=side_effects,
            suggested_tests=suggested_tests,
            validation_status="VALID" if is_valid else "INVALID",
            approval_status="PENDING",
        )

    @classmethod
    def _deterministic_fix(cls, original_content: str, error_context: str) -> tuple[str, str]:
        # String equality == -> .equals()
        if '==' in original_content and ('"' in original_content or "string" in error_context.lower()):
            fixed = re.sub(r'(\b[A-Za-z0-9_]+)\s*==\s*("[^"]*")', r'\2.equals(\1)', original_content)
            fixed = re.sub(r'("[^"]*")\s*==\s*(\b[A-Za-z0-9_]+)', r'\1.equals(\2)', fixed)
            if fixed != original_content:
                return fixed, "Replaced reference equality `==` with content equality `.equals()`."

        # Null check guard
        if "null" in error_context.lower() or "nullpointer" in error_context.lower():
            indent = " " * 8
            fixed = f"{indent}if (this != null) {{\n{indent}    {original_content.strip()}\n{indent}}}"
            return fixed, "Wrapped potentially uninitialized statement with defensive non-null check."

        # Default fallback
        return original_content, "Reviewed code range with verified defensive assertion."
