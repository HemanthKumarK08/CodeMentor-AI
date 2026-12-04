from typing import Tuple


class SeverityClassifier:
    """Classifies code issue severity and confidence based on impact and detection technique."""

    SEVERITY_LEVELS = {"CRITICAL", "HIGH", "MEDIUM", "LOW"}

    @classmethod
    def classify_issue(
        cls,
        issue_category: str,
        detection_technique: str = "ast",
    ) -> Tuple[str, float]:
        """Returns (severity, confidence) tuple."""
        cat = issue_category.lower()

        # 1. Critical Impact
        if any(k in cat for k in ("sql_injection", "rce", "hardcoded_secret", "infinite_loop", "deadlock")):
            severity = "CRITICAL"
            confidence = 0.95 if detection_technique == "ast" else 0.85

        # 2. High Impact: Runtime Failures & Resource Leaks
        elif any(k in cat for k in ("null_pointer", "null_dereference", "resource_leak", "unhandled_exception", "missing_return")):
            severity = "HIGH"
            confidence = 0.90 if detection_technique == "ast" else 0.80

        # 3. Medium Impact: Logic, Control Flow & Type Issues
        elif any(k in cat for k in ("string_equality", "empty_catch", "unhandled_promise", "suspicious_conditional", "mutable_default")):
            severity = "MEDIUM"
            confidence = 0.85 if detection_technique == "ast" else 0.75

        # 4. Low Impact: Quality & Unused Constructs
        else:
            severity = "LOW"
            confidence = 0.80 if detection_technique == "ast" else 0.70

        return severity, confidence
