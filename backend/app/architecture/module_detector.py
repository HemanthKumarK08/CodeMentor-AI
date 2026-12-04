import os
import re
from typing import List, Dict, Any, Set, Optional
from app.architecture.architecture_models import ComponentData
from app.architecture.root_resolver import RootResolver


class ModuleDetector:
    """Detects logical modules, packages, and architectural tiers across repository files."""

    TIER_MAPPING = {
        "entry": {"main", "app", "cmd", "cli", "server", "runner", "application"},
        "presentation": {"ui", "views", "components", "pages", "frontend", "screens", "panels", "gui", "edit"},
        "controller": {
            "engine", "controllers", "controller", "handlers", "services", "service", "logic",
            "interview_engine", "feedback_engine", "ai_generator", "generator"
        },
        "persistence": {"data", "db", "database", "repository", "repositories", "dao", "store", "question_import"},
        "domain": {"model", "models", "entities", "entity", "domain", "schemas", "dto", "student", "admin", "role", "roles"},
        "utility": {
            "utils", "util", "helpers", "helper", "common", "tools", "sound", "config",
            "check_gemini", "test_models", "auth", "security", "validator"
        },
    }

    TIER_ORDER = ["entry", "presentation", "controller", "domain", "persistence", "utility", "general"]

    NON_CODE_EXTENSIONS = {".md", ".txt", ".csv", ".json", ".xml", ".yaml", ".yml", ".gitkeep", ".gitignore", ".lock"}

    @classmethod
    def detect_modules(
        cls,
        files: List[Any],  # RepositoryFile models or objects with file_path, language
        root_path: str,
        relative_root: Optional[str] = None,
    ) -> List[ComponentData]:
        # If relative_root not explicitly provided, resolve it generically
        if relative_root is None:
            root_info = RootResolver.resolve_application_root(files, root_path)
            relative_root = root_info.relative_root

        packages: Dict[str, Dict[str, Any]] = {}

        # First, check if any code files exist
        has_code_files = any(
            (getattr(f, "language", "") or "").lower() not in ("markdown", "plain text", "unknown")
            and os.path.splitext(getattr(f, "file_path", ""))[1].lower() not in cls.NON_CODE_EXTENSIONS
            for f in files
        )

        for f in files:
            path = getattr(f, "file_path", "")
            lang = (getattr(f, "language", "") or "").lower()
            if not path:
                continue

            fname = os.path.basename(path)
            # Skip hidden files / dotfiles (e.g. .gitignore, .gitkeep)
            if fname.startswith("."):
                continue

            ext = os.path.splitext(path)[1].lower()

            # Skip non-code files from generating standalone software modules when code exists
            if has_code_files and (
                ext in cls.NON_CODE_EXTENSIONS
                or ext in (".sh", ".bash", ".bat", ".cmd", ".command")
                or "assets" in path.replace("\\", "/").lower().split("/")
            ):
                continue

            # Determine package / module name
            pkg_name = cls._extract_package_name(path, lang, root_path, relative_root)
            if not pkg_name:
                continue

            if pkg_name not in packages:
                packages[pkg_name] = {
                    "files": [],
                    "languages": set(),
                    "total_lines": 0,
                }

            packages[pkg_name]["files"].append(path)
            packages[pkg_name]["languages"].add(lang)
            packages[pkg_name]["total_lines"] += getattr(f, "line_count", 0)

        # Convert to ComponentData
        module_components: List[ComponentData] = []
        for pkg_name, data in packages.items():
            tier = cls._classify_tier(pkg_name)
            desc = cls._generate_module_description(pkg_name, tier, len(data["files"]), list(data["languages"]))

            module_components.append(
                ComponentData(
                    component_key=f"module:{pkg_name}",
                    component_name=pkg_name,
                    component_type="package" if any("java" in l for l in data["languages"]) else "module",
                    file_path=data["files"][0] if data["files"] else None,
                    description=desc,
                    confidence=0.95,
                    metadata={
                        "tier": tier,
                        "file_count": len(data["files"]),
                        "files": sorted(data["files"]),
                        "languages": sorted(list(data["languages"])),
                        "total_lines": data["total_lines"],
                    },
                )
            )

        return sorted(module_components, key=lambda m: m.component_name)

    @classmethod
    def _extract_package_name(cls, file_path: str, language: str, root_path: str, relative_root: str = "") -> str:
        """Extracts declared package or folder-based / file-based module name."""
        norm_path = file_path.replace("\\", "/").strip("/")

        # For Java files, read package declaration from actual file on disk if possible
        if language == "java":
            full_path = os.path.join(root_path, norm_path)
            if os.path.isfile(full_path):
                try:
                    with open(full_path, "r", encoding="utf-8", errors="replace") as f:
                        for _ in range(15):
                            line = f.readline()
                            if not line:
                                break
                            m = re.match(r"^\s*package\s+([\w\.]+)\s*;", line)
                            if m:
                                return m.group(1).strip()
                except Exception:
                    pass

        # Compute application-relative path
        app_path = norm_path
        if relative_root:
            rel_clean = relative_root.strip("/")
            if norm_path.startswith(f"{rel_clean}/"):
                app_path = norm_path[len(rel_clean) + 1:]
            elif norm_path == rel_clean:
                return rel_clean

        parts = app_path.split("/")

        # Python & JS/TS: Top-level single files are discrete modules
        if len(parts) == 1:
            base_name = os.path.splitext(parts[0])[0]
            if base_name and base_name not in ("__init__", "package-info"):
                return base_name
            return "root"

        # Nested directories:
        # Skip generic top-level 'src', 'lib', 'source' if nested further
        if parts[0] in ("src", "lib", "app", "source") and len(parts) > 2:
            return parts[1]

        return parts[0]

    @classmethod
    def _classify_tier(cls, module_name: str) -> str:
        """Classifies module into an architectural tier with priority ordering."""
        name_lower = module_name.lower().split(".")[-1]

        for tier in cls.TIER_ORDER:
            if tier == "general":
                continue
            keywords = cls.TIER_MAPPING.get(tier, set())
            if name_lower in keywords:
                return tier
            for kw in keywords:
                if kw in name_lower:
                    return tier

        return "general"

    @classmethod
    def _generate_module_description(cls, name: str, tier: str, file_count: int, languages: List[str]) -> str:
        tier_names = {
            "entry": "Application Entry & Lifecycle Tier",
            "presentation": "Presentation & User Interface Tier",
            "controller": "Engine & Business Logic Controller Tier",
            "domain": "Domain Entity & Data Model Tier",
            "persistence": "Persistence & Storage Access Tier",
            "utility": "Utility & Support Infrastructure Tier",
            "general": "Core Application Module",
        }
        tier_title = tier_names.get(tier, "Application Module")
        lang_str = ", ".join(languages).title() if languages else "Source"
        return f"{tier_title} containing {file_count} {lang_str} file(s)."
