import re
from typing import List, Dict, Any, Tuple, Optional
from app.test_generation.test_generation_schemas import TestCaseItem, TestQualityReportResponse


class TestQualityAnalyzer:
    """Evaluates generated test suites on assertion depth, edge case coverage, and redundancy."""

    @classmethod
    def analyze_suite(
        cls,
        suite_id: str,
        test_cases: List[TestCaseItem],
        script_content: Optional[str] = None,
    ) -> TestQualityReportResponse:
        """Computes multi-dimensional quality metrics for a test suite."""
        if not test_cases:
            return TestQualityReportResponse(
                suite_id=suite_id,
                quality_score=0,
                assertion_density=0.0,
                edge_case_ratio=0.0,
                negative_test_ratio=0.0,
                missing_scenarios=["No test cases defined."],
                warnings=["Empty test suite."],
                improvement_advice="Generate test cases for functions and error states.",
            )

        total_cases = len(test_cases)
        edge_count = sum(1 for c in test_cases if c.category in ("EDGE_CASE", "SECURITY"))
        negative_count = sum(1 for c in test_cases if any(k in (c.expected_output or "").lower() for k in ("exception", "error", "throw", "400", "401", "403", "404", "null")))

        # Assertion density from script if available
        assertion_count = 0
        if script_content:
            assertion_patterns = re.findall(
                r"\b(?:assert\b|assertEquals|assertNotEquals|assertTrue|assertFalse|assertNull|assertNotNull|assertThrows|expect\(|assertThat)\b",
                script_content,
            )
            assertion_count = len(assertion_patterns)
        else:
            assertion_count = total_cases * 2

        assertion_density = round(assertion_count / max(1, total_cases), 2)
        edge_case_ratio = round(edge_count / total_cases, 2)
        negative_test_ratio = round(negative_count / total_cases, 2)

        # Check for duplicate titles
        titles = [c.title.strip().lower() for c in test_cases]
        duplicate_count = len(titles) - len(set(titles))

        # Missing scenarios detection
        missing_scenarios = []
        if edge_count == 0:
            missing_scenarios.append("Missing edge-case coverage (e.g. null input, empty collection, boundary limits).")
        if negative_count == 0:
            missing_scenarios.append("Missing negative test cases for exception and failure scenarios.")
        if assertion_density < 1.0:
            missing_scenarios.append("Low assertion density: tests may lack concrete output assertions.")

        warnings = []
        if duplicate_count > 0:
            warnings.append(f"{duplicate_count} duplicate or redundant test case(s) detected.")

        # Compute composite quality score (0 to 100)
        score = 50  # Baseline
        score += min(20, int(assertion_density * 8))
        score += min(15, int(edge_case_ratio * 30))
        score += min(15, int(negative_test_ratio * 30))
        if duplicate_count > 0:
            score -= duplicate_count * 10
        if not missing_scenarios:
            score += 10

        final_score = max(10, min(100, score))

        advice = "Test suite covers diverse positive and negative paths."
        if missing_scenarios:
            advice = "Recommendation: " + " ".join(missing_scenarios)

        return TestQualityReportResponse(
            suite_id=suite_id,
            quality_score=final_score,
            assertion_density=assertion_density,
            edge_case_ratio=edge_case_ratio,
            negative_test_ratio=negative_test_ratio,
            missing_scenarios=missing_scenarios,
            warnings=warnings,
            improvement_advice=advice,
        )
