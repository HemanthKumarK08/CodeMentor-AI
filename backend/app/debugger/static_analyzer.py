import os
import re
import uuid
from typing import List, Dict, Any, Optional
from app.debugger.debugger_schemas import IssueItem
from app.debugger.severity_classifier import SeverityClassifier


class StaticCodeAnalyzer:
    """Performs language-aware static code inspection to detect defects, security risks, and code smells."""

    EXTENSION_MAP = {
        ".java": "java",
        ".py": "python",
        ".js": "javascript",
        ".jsx": "javascript",
        ".ts": "typescript",
        ".tsx": "typescript",
        ".sql": "sql",
    }

    @classmethod
    def analyze_project(
        cls,
        project_root: str,
        target_file: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """Walks project directory and analyzes relevant source files, avoiding false positives and deduplicating."""
        raw_issues: List[Dict[str, Any]] = []
        if not os.path.exists(project_root):
            return raw_issues

        seen_keys = set()

        for root, dirs, files in os.walk(project_root):
            dirs[:] = [
                d for d in dirs
                if not d.startswith(".") and d not in ("node_modules", "venv", "__pycache__", "target", "build", "dist", ".backups")
            ]
            for file_name in files:
                ext = os.path.splitext(file_name)[1].lower()
                lang = cls.EXTENSION_MAP.get(ext)
                if not lang:
                    continue

                abs_file = os.path.join(root, file_name)
                rel_file = os.path.relpath(abs_file, project_root)

                if target_file and rel_file != target_file:
                    continue

                try:
                    with open(abs_file, "r", encoding="utf-8", errors="replace") as f:
                        lines = f.readlines()
                    file_issues = cls._analyze_file(lines, rel_file, lang)
                    for item in file_issues:
                        dedup_key = (item.file_path, item.start_line, item.title)
                        if dedup_key in seen_keys:
                            continue
                        seen_keys.add(dedup_key)

                        raw_issues.append({
                            "title": item.title,
                            "issue_type": item.issue_type,
                            "severity": item.severity,
                            "confidence": item.confidence,
                            "file_path": item.file_path,
                            "start_line": item.start_line,
                            "end_line": item.end_line,
                            "description": item.description,
                            "code_snippet": item.code_snippet,
                            "evidence": item.evidence,
                        })
                except Exception:
                    pass

        return raw_issues

    @classmethod
    def analyze_repository_files(
        cls,
        files: List[Any],  # RepositoryFile list
        root_path: str,
        target_file_path: Optional[str] = None,
    ) -> List[IssueItem]:
        issues: List[IssueItem] = []
        seen_keys = set()

        for f in files:
            file_path = getattr(f, "file_path", "")
            language = (getattr(f, "language", "") or "").lower()
            if not file_path:
                continue

            if target_file_path and file_path != target_file_path:
                continue

            full_path = os.path.join(root_path, file_path)
            if not os.path.isfile(full_path):
                continue

            try:
                with open(full_path, "r", encoding="utf-8", errors="replace") as file_obj:
                    lines = file_obj.readlines()

                file_issues = cls._analyze_file(lines, file_path, language)
                for item in file_issues:
                    dedup_key = (item.file_path, item.start_line, item.title)
                    if dedup_key not in seen_keys:
                        seen_keys.add(dedup_key)
                        issues.append(item)
            except Exception:
                pass

        return issues

    @classmethod
    def _analyze_file(cls, lines: List[str], file_path: str, language: str) -> List[IssueItem]:
        issues: List[IssueItem] = []

        lang_clean = (language or "").lower().strip()
        if lang_clean == "java":
            issues.extend(cls._analyze_java(lines, file_path))
        elif lang_clean == "python":
            issues.extend(cls._analyze_python(lines, file_path))
        elif lang_clean in ("javascript", "typescript", "jsx", "tsx"):
            issues.extend(cls._analyze_js_ts(lines, file_path))
        elif lang_clean == "sql":
            issues.extend(cls._analyze_sql(lines, file_path))

        return issues

    # ---------------------------------------------------------
    # JAVA RULES
    # ---------------------------------------------------------
    @classmethod
    def _analyze_java(cls, lines: List[str], file_path: str) -> List[IssueItem]:
        issues: List[IssueItem] = []

        for idx, line in enumerate(lines, start=1):
            clean = line.strip()
            if not clean or clean.startswith("//") or clean.startswith("*"):
                continue

            # 1. String equality using == with string literal instead of .equals()
            if re.search(r'\b[A-Za-z0-9_]+\s*==\s*"[^"]*"', clean) or re.search(r'"[^"]*"\s*==\s*[A-Za-z0-9_]+', clean):
                sev, conf = SeverityClassifier.classify_issue("string_equality", "ast")
                issues.append(
                    IssueItem(
                        id=f"iss_{uuid.uuid4().hex[:8]}",
                        title="String comparison using reference equality `==`",
                        issue_type="logic_defect",
                        severity=sev,
                        confidence=conf,
                        file_path=file_path,
                        start_line=idx,
                        end_line=idx,
                        code_snippet=clean,
                        description=(
                            "In Java, `==` tests object reference identity rather than content equality. "
                            "Comparing a string variable against a literal with `==` can fail unpredictably. "
                            "How to verify: Confirm whether value equality was intended and replace with `.equals()`."
                        ),
                        evidence={
                            "line": idx,
                            "statement": clean,
                            "finding_kind": "CONFIRMED_DEFECT",
                            "verification_advice": "Replace `==` with `\"literal\".equals(variable)` or `Objects.equals()`.",
                        },
                    )
                )

            # 2. Empty catch block
            if re.search(r"catch\s*\([^\)]+\)\s*\{\s*\}", clean):
                sev, conf = SeverityClassifier.classify_issue("empty_catch", "ast")
                issues.append(
                    IssueItem(
                        id=f"iss_{uuid.uuid4().hex[:8]}",
                        title="Empty catch block swallowing exception",
                        issue_type="unhandled_exception",
                        severity=sev,
                        confidence=conf,
                        file_path=file_path,
                        start_line=idx,
                        end_line=idx,
                        code_snippet=clean,
                        description=(
                            "Swallowing exceptions without logging or re-throwing conceals runtime failures, making debugging difficult. "
                            "How to verify: Check if the exception can be logged or if an explicit comment explains why it is safely ignored."
                        ),
                        evidence={
                            "line": idx,
                            "statement": clean,
                            "finding_kind": "HEURISTIC_WARNING",
                            "verification_advice": "Add logging (`logger.warn(...)`) or re-throw as an unchecked exception.",
                        },
                    )
                )

            # 3. Unclosed I/O streams without try-with-resources
            if re.search(r"(?:new\s+FileWriter|new\s+FileReader|new\s+FileInputStream|new\s+FileOutputStream)\b", clean):
                # Robust try-with-resources check: inspect current line and up to 3 preceding lines
                is_try_with_resources = False
                for check_idx in range(max(0, idx - 3), min(len(lines), idx + 1)):
                    chk_line = lines[check_idx].lower()
                    if "try (" in chk_line or "try(" in chk_line:
                        is_try_with_resources = True
                        break

                if not is_try_with_resources:
                    sev, conf = SeverityClassifier.classify_issue("resource_leak", "heuristic")
                    issues.append(
                        IssueItem(
                            id=f"iss_{uuid.uuid4().hex[:8]}",
                            title="Potential unclosed I/O resource leak",
                            issue_type="resource_leak",
                            severity=sev,
                            confidence=conf,
                            file_path=file_path,
                            start_line=idx,
                            end_line=idx,
                            code_snippet=clean,
                            description=(
                                "I/O streams should use Java try-with-resources syntax (`try (FileWriter fw = ...)`) to prevent file handle exhaustion. "
                                "How to verify: Ensure the stream is enclosed in try-with-resources or explicitly closed in a `finally` block."
                            ),
                            evidence={
                                "line": idx,
                                "statement": clean,
                                "finding_kind": "HEURISTIC_WARNING",
                                "verification_advice": "Wrap stream instantiation in a `try (...)` block.",
                            },
                        )
                    )

            # 4. Dangerous potential null dereference on method chain
            if re.search(r"\b[a-zA-Z0-9_]+\.get[A-Z][a-zA-Z0-9_]*\(\)\.[a-zA-Z0-9_]+\(", clean):
                if not any(k in clean for k in ("if (", "if(", "null", "Optional")):
                    sev, conf = SeverityClassifier.classify_issue("null_pointer", "heuristic")
                    issues.append(
                        IssueItem(
                            id=f"iss_{uuid.uuid4().hex[:8]}",
                            title="Chained method call with potential NullPointerException",
                            issue_type="null_dereference",
                            severity=sev,
                            confidence=conf,
                            file_path=file_path,
                            start_line=idx,
                            end_line=idx,
                            code_snippet=clean,
                            description=(
                                "Chained method invocations without intervening null verification can trigger unhandled NullPointerExceptions if the getter returns null. "
                                "How to verify: Check if the getter can return null in edge cases or if a defensive check is required."
                            ),
                            evidence={
                                "line": idx,
                                "statement": clean,
                                "finding_kind": "HEURISTIC_WARNING",
                                "verification_advice": "Check whether the intermediate object can be null before chaining.",
                            },
                        )
                    )

        return issues

    # ---------------------------------------------------------
    # PYTHON RULES
    # ---------------------------------------------------------
    @classmethod
    def _analyze_python(cls, lines: List[str], file_path: str) -> List[IssueItem]:
        issues: List[IssueItem] = []

        for idx, line in enumerate(lines, start=1):
            clean = line.strip()
            if not clean or clean.startswith("#"):
                continue

            # 1. Mutable default argument
            if re.search(r"def\s+[a-zA-Z0-9_]+\s*\(.*?(?:=\s*\[\]|=\s*\{\})", clean):
                sev, conf = SeverityClassifier.classify_issue("mutable_default", "ast")
                issues.append(
                    IssueItem(
                        id=f"iss_{uuid.uuid4().hex[:8]}",
                        title="Mutable default argument in function definition",
                        issue_type="logic_defect",
                        severity=sev,
                        confidence=conf,
                        file_path=file_path,
                        start_line=idx,
                        end_line=idx,
                        code_snippet=clean,
                        description=(
                            "Default parameter values in Python are evaluated once when the function is defined. "
                            "Mutable defaults like `[]` or `{}` retain modifications across multiple invocations. "
                            "How to verify: Use `None` as the default value and initialize a fresh list/dict inside the function body."
                        ),
                        evidence={
                            "line": idx,
                            "statement": clean,
                            "finding_kind": "CONFIRMED_DEFECT",
                            "verification_advice": "Change default to `None` and do `if items is None: items = []`.",
                        },
                    )
                )

            # 2. Bare except
            if re.match(r"^except\s*:", clean):
                sev, conf = SeverityClassifier.classify_issue("empty_catch", "ast")
                issues.append(
                    IssueItem(
                        id=f"iss_{uuid.uuid4().hex[:8]}",
                        title="Bare `except:` catches system-exiting exceptions",
                        issue_type="unhandled_exception",
                        severity=sev,
                        confidence=conf,
                        file_path=file_path,
                        start_line=idx,
                        end_line=idx,
                        code_snippet=clean,
                        description=(
                            "A bare `except:` catches `BaseException`, unintentionally suppressing `KeyboardInterrupt` and `SystemExit`. "
                            "How to verify: Catch `except Exception:` instead unless system-level signal suppression is explicitly required."
                        ),
                        evidence={
                            "line": idx,
                            "statement": clean,
                            "finding_kind": "HEURISTIC_WARNING",
                            "verification_advice": "Replace `except:` with `except Exception:`.",
                        },
                    )
                )

            # 3. Dynamic code execution (eval/exec)
            if re.search(r"\b(eval|exec)\s*\(", clean):
                sev, conf = SeverityClassifier.classify_issue("rce", "ast")
                issues.append(
                    IssueItem(
                        id=f"iss_{uuid.uuid4().hex[:8]}",
                        title="Dynamic code execution with `eval()` or `exec()`",
                        issue_type="security_vulnerability",
                        severity=sev,
                        confidence=conf,
                        file_path=file_path,
                        start_line=idx,
                        end_line=idx,
                        code_snippet=clean,
                        description=(
                            "Invoking `eval` or `exec` on dynamic or untrusted strings creates arbitrary code execution vulnerabilities. "
                            "How to verify: Check if the expression comes from user input or can be replaced with `ast.literal_eval()` or a safe parser."
                        ),
                        evidence={
                            "line": idx,
                            "statement": clean,
                            "finding_kind": "HEURISTIC_WARNING",
                            "verification_advice": "Use `ast.literal_eval()` for literal parsing, or a structured domain-specific parser.",
                        },
                    )
                )

        return issues

    # ---------------------------------------------------------
    # JAVASCRIPT / TYPESCRIPT RULES
    # ---------------------------------------------------------
    @classmethod
    def _analyze_js_ts(cls, lines: List[str], file_path: str) -> List[IssueItem]:
        issues: List[IssueItem] = []

        for idx, line in enumerate(lines, start=1):
            clean = line.strip()
            if not clean or clean.startswith("//") or clean.startswith("/*"):
                continue

            # 1. Loose equality check (avoid false positive on standard nullish check idiom == null / != null)
            if "== null" not in clean and "!= null" not in clean:
                if re.search(r"(?<![!=])={2}(?!=)", clean) or re.search(r"(?<![!=])!=(?!=)", clean):
                    sev, conf = SeverityClassifier.classify_issue("suspicious_conditional", "heuristic")
                    issues.append(
                        IssueItem(
                            id=f"iss_{uuid.uuid4().hex[:8]}",
                            title="Loose equality operator `==` or `!=` used",
                            issue_type="logic_defect",
                            severity=sev,
                            confidence=conf,
                            file_path=file_path,
                            start_line=idx,
                            end_line=idx,
                            code_snippet=clean,
                            description=(
                                "Loose equality operators trigger implicit JavaScript type coercion, which can produce unexpected comparison results. "
                                "How to verify: Use strict equality `===` or `!==` unless type coercion is explicitly intended."
                            ),
                            evidence={
                                "line": idx,
                                "statement": clean,
                                "finding_kind": "HEURISTIC_WARNING",
                                "verification_advice": "Replace `==` with `===` and `!=` with `!==`.",
                            },
                        )
                    )

            # 2. innerHTML assignment
            if ".innerHTML" in clean and "=" in clean:
                sev, conf = SeverityClassifier.classify_issue("rce", "heuristic")
                issues.append(
                    IssueItem(
                        id=f"iss_{uuid.uuid4().hex[:8]}",
                        title="Direct `innerHTML` assignment (Cross-Site Scripting risk)",
                        issue_type="security_vulnerability",
                        severity=sev,
                        confidence=conf,
                        file_path=file_path,
                        start_line=idx,
                        end_line=idx,
                        code_snippet=clean,
                        description=(
                            "Assigning raw strings to `innerHTML` bypasses DOM sanitization and can lead to Cross-Site Scripting (XSS). "
                            "How to verify: Use `textContent` for plain text or sanitize input with DOMPurify before assigning HTML."
                        ),
                        evidence={
                            "line": idx,
                            "statement": clean,
                            "finding_kind": "HEURISTIC_WARNING",
                            "verification_advice": "Use `element.textContent = ...` or sanitize with a library like DOMPurify.",
                        },
                    )
                )

        return issues

    # ---------------------------------------------------------
    # SQL RULES
    # ---------------------------------------------------------
    @classmethod
    def _analyze_sql(cls, lines: List[str], file_path: str) -> List[IssueItem]:
        issues: List[IssueItem] = []

        full_content = " ".join(lines)
        statements = full_content.split(";")

        for stmt in statements:
            clean = stmt.strip()
            if not clean:
                continue

            # Unconditional DELETE or UPDATE
            if re.match(r"^DELETE\s+FROM\s+[a-zA-Z0-9_]+$", clean, re.IGNORECASE) or (
                re.match(r"^UPDATE\s+[a-zA-Z0-9_]+\s+SET", clean, re.IGNORECASE) and "WHERE" not in clean.upper()
            ):
                sev, conf = SeverityClassifier.classify_issue("sql_injection", "ast")
                issues.append(
                    IssueItem(
                        id=f"iss_{uuid.uuid4().hex[:8]}",
                        title="Destructive SQL statement without WHERE clause",
                        issue_type="security_vulnerability",
                        severity=sev,
                        confidence=conf,
                        file_path=file_path,
                        start_line=1,
                        end_line=1,
                        code_snippet=clean[:120],
                        description=(
                            "Executing an UPDATE or DELETE without a WHERE clause will modify or wipe every row in the target table. "
                            "How to verify: Confirm whether a full-table operation is intentional or if a filtering predicate was omitted."
                        ),
                        evidence={
                            "statement": clean,
                            "finding_kind": "CONFIRMED_DEFECT",
                            "verification_advice": "Add a `WHERE id = ...` clause to restrict row impact.",
                        },
                    )
                )

        return issues


StaticAnalyzer = StaticCodeAnalyzer
