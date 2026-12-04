import os
from typing import List, Dict, Any, Optional, Set
from pydantic import BaseModel, Field


class ApplicationRootInfo(BaseModel):
    root_path: str
    relative_root: str = ""
    is_nested: bool = False
    confidence: float = 1.0
    primary_language: str = "unknown"
    manifest_files: List[str] = Field(default_factory=list)
    entry_point_files: List[str] = Field(default_factory=list)
    evidence: List[str] = Field(default_factory=list)
    is_ambiguous: bool = False
    candidate_roots: List[Dict[str, Any]] = Field(default_factory=list)

    @property
    def effective_root_path(self) -> str:
        if self.relative_root:
            return os.path.normpath(os.path.join(self.root_path, self.relative_root))
        return self.root_path


class RootResolver:
    """
    Recursively inspects imported repository directory structures to detect whether
    the application logic is housed in a nested root directory or at the repository root.
    Never hardcodes repository names or specific directory names.
    """

    MANIFEST_PATTERNS = {
        "python": {"requirements.txt", "pyproject.toml", "setup.py", "pipfile", "environment.yml"},
        "javascript": {"package.json", "tsconfig.json", "lerna.json"},
        "java": {"pom.xml", "build.gradle", "build.gradle.kts", "settings.gradle"},
        "go": {"go.mod"},
        "rust": {"cargo.toml"},
    }

    ENTRY_POINT_PATTERNS = {
        "python": {"main.py", "app.py", "wsgi.py", "asgi.py", "manage.py", "run.py", "server.py"},
        "javascript": {"index.js", "index.ts", "server.js", "server.ts", "app.js", "app.ts", "main.js", "main.ts"},
        "java": {"main.java", "application.java", "app.java"},
    }

    SCRIPT_PATTERNS = {"run.sh", "start.sh", "launch.sh", "makefile", "docker-compose.yml", "dockerfile"}

    SOURCE_EXTENSIONS = {
        ".py": "python",
        ".java": "java",
        ".js": "javascript",
        ".jsx": "javascript",
        ".ts": "typescript",
        ".tsx": "typescript",
        ".go": "go",
        ".rs": "rust",
        ".c": "c",
        ".cpp": "cpp",
        ".cs": "csharp",
        ".rb": "ruby",
        ".php": "php",
    }

    @classmethod
    def resolve_application_root(
        cls,
        files: List[Any],
        repo_root: str,
    ) -> ApplicationRootInfo:
        """
        Evaluates directory candidates across the repository to identify the true application root.
        """
        # Collect file metadata
        file_entries: List[Dict[str, Any]] = []
        total_source_files = 0
        total_source_lines = 0

        for f in files:
            path = getattr(f, "file_path", "")
            if not path:
                continue
            path_norm = path.replace("\\", "/").strip("/")
            ext = os.path.splitext(path_norm)[1].lower()
            lang = cls.SOURCE_EXTENSIONS.get(ext, "")
            lines = getattr(f, "line_count", 0) or 0
            is_code = bool(lang)

            if is_code:
                total_source_files += 1
                total_source_lines += lines

            file_entries.append({
                "path": path_norm,
                "name": os.path.basename(path_norm).lower(),
                "dir": os.path.dirname(path_norm),
                "ext": ext,
                "lang": lang,
                "lines": lines,
                "is_code": is_code,
            })

        # Identify candidate directories (top-level and 1-level deep)
        candidate_dirs: Set[str] = {""}
        for fe in file_entries:
            d = fe["dir"]
            if d:
                parts = d.split("/")
                candidate_dirs.add(parts[0])  # top-level folder
                if len(parts) > 1:
                    candidate_dirs.add(f"{parts[0]}/{parts[1]}")

        # Score each candidate directory
        scored_candidates: List[Dict[str, Any]] = []

        for c_dir in candidate_dirs:
            c_score = 0.0
            manifests_found: List[str] = []
            entries_found: List[str] = []
            scripts_found: List[str] = []
            c_source_files = 0
            c_source_lines = 0
            detected_languages: Dict[str, int] = {}

            for fe in file_entries:
                p = fe["path"]
                # Is file directly in c_dir?
                is_direct = (fe["dir"] == c_dir)
                # Is file under c_dir subtree?
                is_under = (p.startswith(f"{c_dir}/") if c_dir else True)

                if is_under and fe["is_code"]:
                    c_source_files += 1
                    c_source_lines += fe["lines"]
                    detected_languages[fe["lang"]] = detected_languages.get(fe["lang"], 0) + 1

                if is_direct:
                    fname = fe["name"]
                    # Manifest check
                    for lang, manifest_set in cls.MANIFEST_PATTERNS.items():
                        if fname in manifest_set:
                            manifests_found.append(fname)
                            c_score += 15.0

                    # Entry point check
                    for lang, entry_set in cls.ENTRY_POINT_PATTERNS.items():
                        if fname in entry_set:
                            entries_found.append(fname)
                            c_score += 20.0

                    # Script check
                    if fname in cls.SCRIPT_PATTERNS:
                        scripts_found.append(fname)
                        c_score += 5.0

            # Source density scoring
            if total_source_files > 0:
                file_ratio = c_source_files / total_source_files
                c_score += file_ratio * 25.0
            if total_source_lines > 0:
                line_ratio = c_source_lines / total_source_lines
                c_score += line_ratio * 25.0

            primary_lang = "unknown"
            if detected_languages:
                primary_lang = max(detected_languages.items(), key=lambda x: x[1])[0]

            scored_candidates.append({
                "directory": c_dir,
                "score": round(c_score, 2),
                "manifests": manifests_found,
                "entry_points": entries_found,
                "scripts": scripts_found,
                "source_files": c_source_files,
                "source_lines": c_source_lines,
                "primary_language": primary_lang,
            })

        scored_candidates.sort(key=lambda x: x["score"], reverse=True)

        # Inspect root "" vs nested candidates
        root_cand = next((c for c in scored_candidates if c["directory"] == ""), None)
        nested_candidates = [c for c in scored_candidates if c["directory"] != "" and "/" not in c["directory"]]

        # Check for ambiguity: multiple top-level directories with both manifest & entry point and substantial score
        viable_nested = [
            c for c in nested_candidates
            if (c["manifests"] or c["entry_points"]) and c["source_files"] > 0
        ]

        if len(viable_nested) > 1:
            top_scores = [c["score"] for c in viable_nested[:2]]
            # If top two candidates are within 25% score of each other (e.g. frontend/ and backend/), it's ambiguous
            if abs(top_scores[0] - top_scores[1]) < 0.25 * max(top_scores[0], 1.0):
                return ApplicationRootInfo(
                    root_path=repo_root,
                    relative_root="",
                    is_nested=False,
                    confidence=0.7,
                    primary_language=root_cand["primary_language"] if root_cand else "unknown",
                    manifest_files=root_cand["manifests"] if root_cand else [],
                    entry_point_files=root_cand["entry_points"] if root_cand else [],
                    evidence=["Multiple balanced application roots detected (monorepo). Retaining repository root."],
                    is_ambiguous=True,
                    candidate_roots=scored_candidates,
                )

        # Hollow wrapper detection:
        # If the repository root "" has NO manifests, NO entry points, and < 10% of code,
        # but a single nested directory has manifests/entry points and holds > 80% of code:
        if viable_nested and root_cand:
            best_nested = viable_nested[0]
            root_has_anchor = bool(root_cand["manifests"] or root_cand["entry_points"])
            nested_has_anchor = bool(best_nested["manifests"] or best_nested["entry_points"])

            # Check if root is just documentation / wrapper
            root_code_ratio = (
                (root_cand["source_lines"] - best_nested["source_lines"]) / max(total_source_lines, 1)
                if total_source_lines > 0 else 0
            )

            if not root_has_anchor and nested_has_anchor and root_code_ratio < 0.15:
                evidence = [
                    f"Selected nested application root `{best_nested['directory']}` (score: {best_nested['score']}).",
                    f"Outer repository contains no application entry points or manifests.",
                    f"Nested root holds {best_nested['source_files']} source files ({best_nested['source_lines']} LOC).",
                ]
                if best_nested["entry_points"]:
                    evidence.append(f"Detected entry points: {', '.join(best_nested['entry_points'])}")
                if best_nested["manifests"]:
                    evidence.append(f"Detected manifests: {', '.join(best_nested['manifests'])}")

                return ApplicationRootInfo(
                    root_path=repo_root,
                    relative_root=best_nested["directory"],
                    is_nested=True,
                    confidence=0.95,
                    primary_language=best_nested["primary_language"],
                    manifest_files=best_nested["manifests"],
                    entry_point_files=best_nested["entry_points"],
                    evidence=evidence,
                    is_ambiguous=False,
                    candidate_roots=scored_candidates,
                )

        # Default: Repository root is the application root
        return ApplicationRootInfo(
            root_path=repo_root,
            relative_root="",
            is_nested=False,
            confidence=0.9,
            primary_language=root_cand["primary_language"] if root_cand else "unknown",
            manifest_files=root_cand["manifests"] if root_cand else [],
            entry_point_files=root_cand["entry_points"] if root_cand else [],
            evidence=["Repository root contains primary project configuration or balanced source tree."],
            is_ambiguous=False,
            candidate_roots=scored_candidates,
        )
