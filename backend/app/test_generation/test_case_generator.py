import os
import re
import json
import uuid
import logging
from typing import List, Dict, Any, Optional

from app.ai.gemini_client import GeminiClient
from app.test_generation.test_generation_schemas import TestCaseItem

logger = logging.getLogger("codementor.test_generation.cases")


class TestCaseGenerator:
    """Generates structured test case specifications from actual repository source code."""

    @classmethod
    def generate_cases(
        cls,
        project_root: str,
        target_type: str,
        target_identifier: str,
        framework: str,
        categories: List[str],
        test_count: int = 5,
        target_source: Optional[str] = None,
        symbols: Optional[List[Dict[str, Any]]] = None,
    ) -> List[TestCaseItem]:
        """Synthesizes structured test case specifications conforming to Pydantic schemas."""
        system_prompt = (
            "You are CodeMentor AI's Principal Software Quality and Test Engineer. "
            "Analyze the verified source code provided inside <untrusted_code_evidence> and generate structured test cases. "
            "Categories to cover: " + ", ".join(categories) + ". "
            "Respond ONLY with a JSON array of objects with fields: "
            "`test_id`, `title`, `category`, `priority`, `preconditions`, `input_data`, `expected_output`, `assertion_strategy`. "
            "Do NOT invent methods that do not exist in the code evidence."
        )

        user_prompt = f"""Generate {test_count} comprehensive test cases for {target_type} `{target_identifier}` using framework `{framework}`.
<untrusted_code_evidence>
Target Identifier: {target_identifier}
Available Symbols:
{json.dumps(symbols[:10] if symbols else [], indent=2)}
Source Code Snippet:
{(target_source or '')[:2500]}
</untrusted_code_evidence>
"""

        try:
            gemini = GeminiClient()
            res = gemini.generate_response(
                prompt=user_prompt,
                system_instruction=system_prompt,
                temperature=0.2,
                max_output_tokens=3000,
            )
            if res and res.content:
                # Extract JSON array from response
                match = re.search(r"\[\s*\{.*\}\s*\]", res.content, re.DOTALL)
                if match:
                    raw_cases = json.loads(match.group(0))
                    parsed = []
                    for idx, c in enumerate(raw_cases[:test_count], start=1):
                        parsed.append(
                            TestCaseItem(
                                id=f"tc_{uuid.uuid4().hex[:8]}",
                                test_id=c.get("test_id", f"TC-{idx:02d}"),
                                title=c.get("title", f"Test Case {idx}"),
                                category=c.get("category", "UNIT").upper(),
                                priority=c.get("priority", "MEDIUM").upper(),
                                preconditions=c.get("preconditions"),
                                input_data=str(c.get("input_data", "")),
                                expected_output=str(c.get("expected_output", "")),
                                assertion_strategy=c.get("assertion_strategy"),
                                evidence={"target": target_identifier},
                            )
                        )
                    if parsed:
                        return parsed
        except Exception as e:
            logger.warning(f"Gemini test case generation failed or unavailable ({e}). Using deterministic fallback.")

        return cls._deterministic_cases(target_type, target_identifier, symbols, test_count)

    @classmethod
    def _deterministic_cases(
        cls,
        target_type: str,
        target_identifier: str,
        symbols: Optional[List[Dict[str, Any]]],
        count: int = 5,
    ) -> List[TestCaseItem]:
        """Generates deterministic structured test cases when LLM is offline."""
        base_name = os.path.splitext(os.path.basename(target_identifier))[0]
        cases: List[TestCaseItem] = []

        # 1. Happy Path Unit Test
        cases.append(
            TestCaseItem(
                id=f"tc_{uuid.uuid4().hex[:8]}",
                test_id="TC-01",
                title=f"test_{base_name}_successful_initialization",
                category="UNIT",
                priority="HIGH",
                preconditions=f"Valid configuration and environment available for {base_name}",
                input_data="Standard valid parameters",
                expected_output=f"{base_name} instance created with valid default state",
                assertion_strategy="Verify instance is not null and default state fields are initialized",
                evidence={"target": target_identifier},
            )
        )

        # 2. Edge Case Null / Empty Input
        cases.append(
            TestCaseItem(
                id=f"tc_{uuid.uuid4().hex[:8]}",
                test_id="TC-02",
                title=f"test_{base_name}_null_or_empty_input_handling",
                category="EDGE_CASE",
                priority="HIGH",
                preconditions=f"{base_name} initialized in test harness",
                input_data="null / None / empty string parameters",
                expected_output="Gracefully handles null or raises explicit IllegalArgumentException",
                assertion_strategy="Verify exception thrown or defensive fallback activated",
                evidence={"target": target_identifier},
            )
        )

        # 3. Boundary Condition Test
        cases.append(
            TestCaseItem(
                id=f"tc_{uuid.uuid4().hex[:8]}",
                test_id="TC-03",
                title=f"test_{base_name}_boundary_limits",
                category="EDGE_CASE",
                priority="MEDIUM",
                preconditions="State initialized near boundary threshold",
                input_data="Integer.MAX_VALUE / 0 / negative coordinates",
                expected_output="Boundary values clamped safely without overflow or crash",
                assertion_strategy="Verify output remains within defined range constraints",
                evidence={"target": target_identifier},
            )
        )

        # 4. Error / Exception Handling
        cases.append(
            TestCaseItem(
                id=f"tc_{uuid.uuid4().hex[:8]}",
                test_id="TC-04",
                title=f"test_{base_name}_invalid_state_transition",
                category="INTEGRATION",
                priority="MEDIUM",
                preconditions="Object in uninitialized or stopped state",
                input_data="Invoke operational methods out of lifecycle order",
                expected_output="Operation rejected with appropriate error state or false return",
                assertion_strategy="Assert state remains unchanged or expected status returned",
                evidence={"target": target_identifier},
            )
        )

        # 5. Security & Defensive Validation
        cases.append(
            TestCaseItem(
                id=f"tc_{uuid.uuid4().hex[:8]}",
                test_id="TC-05",
                title=f"test_{base_name}_defensive_injection_validation",
                category="SECURITY",
                priority="HIGH",
                preconditions="Standard input validation enabled",
                input_data="Malformed strings, path traversal tokens ('../'), or oversized payload",
                expected_output="Untrusted input sanitized or rejected before processing",
                assertion_strategy="Verify no unauthorized side effects or directory escape",
                evidence={"target": target_identifier},
            )
        )

        return cases[:count]
