import os
import re
from typing import List, Dict, Any, Tuple, Set, Optional
import networkx as nx
from app.architecture.architecture_models import RelationshipData, ComponentData


class DependencyAnalyzer:
    """Analyzes source file imports and package dependencies using NetworkX directed graphs."""

    EXTERNAL_ROOTS = {
        # Java
        "java", "javax", "org.springframework", "org.apache", "com.google", "junit", "org.junit",
        # Python Standard Library & Popular Packages
        "sys", "os", "re", "math", "typing", "datetime", "json", "uuid", "hashlib",
        "fastapi", "pydantic", "sqlalchemy", "alembic", "pytest", "numpy", "pandas",
        "tkinter", "customtkinter", "pil", "pillow", "dotenv", "certifi", "urllib",
        "ssl", "time", "random", "docx", "bcrypt", "csv", "collections", "shutil",
        "subprocess", "pathlib", "logging", "asyncio", "threading", "multiprocessing",
        "copy", "functools", "itertools", "tempfile", "io", "base64", "glob",
        # JavaScript / TypeScript
        "react", "react-dom", "react-router-dom", "lucide-react", "clsx", "tailwind-merge",
        "express", "axios", "vite", "vitest", "lodash"
    }

    @classmethod
    def analyze_dependencies(
        cls,
        files: List[Any],
        root_path: str,
        modules: List[ComponentData],
        relative_root: str = "",
    ) -> Tuple[List[RelationshipData], List[List[str]], Dict[str, Any]]:
        """Extracts internal and external dependencies and constructs a NetworkX graph."""
        file_to_module: Dict[str, str] = {}
        for m in modules:
            pkg_files = m.metadata.get("files", [])
            for pf in pkg_files:
                file_to_module[pf] = m.component_key

        nx_graph = nx.DiGraph()
        for m in modules:
            nx_graph.add_node(m.component_key, name=m.component_name, type=m.component_type)

        # Build class-to-module index for known types across modules
        class_to_module: Dict[str, str] = {}
        for m in modules:
            for pf in m.metadata.get("files", []):
                base_name = os.path.splitext(os.path.basename(pf))[0]
                if base_name and base_name not in ("package-info", "index", "__init__"):
                    class_to_module[base_name] = m.component_key

        relationships: List[RelationshipData] = []
        raw_edges: Set[Tuple[str, str, str]] = set()
        unresolved_count = 0
        external_count = 0

        # Scan each file's imports and type references
        for f in files:
            file_path = getattr(f, "file_path", "")
            language = (getattr(f, "language", "") or "").lower()
            if not file_path:
                continue

            full_path = os.path.join(root_path, file_path)
            if not os.path.isfile(full_path):
                continue

            src_module_key = file_to_module.get(file_path)
            if not src_module_key:
                continue

            try:
                with open(full_path, "r", encoding="utf-8", errors="replace") as sf:
                    file_content = sf.read()
            except Exception:
                file_content = ""

            extracted_imports = cls._extract_imports_from_file(full_path, language)

            # 1. Process explicit imports
            for imp in extracted_imports:
                stmt = imp["statement"]
                target_str = imp["target"]
                line_no = imp["line"]

                is_ext = cls._is_external_import(target_str, language)
                if is_ext:
                    external_count += 1
                    continue

                # Resolve target internal module
                target_module_key = cls._resolve_internal_module(target_str, modules)
                if target_module_key and target_module_key != src_module_key:
                    edge_key = (src_module_key, target_module_key, "imports")
                    if edge_key not in raw_edges:
                        raw_edges.add(edge_key)
                        nx_graph.add_edge(src_module_key, target_module_key)
                        relationships.append(
                            RelationshipData(
                                source_key=src_module_key,
                                target_key=target_module_key,
                                relationship_type="imports",
                                evidence={
                                    "source_file": file_path,
                                    "line": line_no,
                                    "statement": stmt,
                                    "target": target_str,
                                },
                                confidence=1.0,
                            )
                        )
                elif not is_ext and not target_module_key:
                    unresolved_count += 1

            # 2. Check for type references across modules (same package, wildcard, or unimported internal types)
            if file_content:
                for cls_name, tgt_mod_key in class_to_module.items():
                    if tgt_mod_key != src_module_key:
                        edge_key = (src_module_key, tgt_mod_key, "imports")
                        if edge_key not in raw_edges:
                            # Search for class reference as distinct identifier in file
                            pattern = rf"\b{re.escape(cls_name)}\b"
                            m = re.search(pattern, file_content)
                            if m:
                                line_no = file_content[:m.start()].count("\n") + 1
                                raw_edges.add(edge_key)
                                nx_graph.add_edge(src_module_key, tgt_mod_key)
                                relationships.append(
                                    RelationshipData(
                                        source_key=src_module_key,
                                        target_key=tgt_mod_key,
                                        relationship_type="imports",
                                        evidence={
                                            "source_file": file_path,
                                            "line": line_no,
                                            "statement": f"references {cls_name}",
                                            "target": cls_name,
                                        },
                                        confidence=0.9,
                                    )
                                )

        # Cycle detection using NetworkX
        cycles: List[List[str]] = []
        try:
            simple_cycles = list(nx.simple_cycles(nx_graph))
            for c in simple_cycles:
                cycles.append([node.replace("module:", "") for node in c])
        except Exception:
            pass

        metrics = {
            "total_dependencies": len(relationships),
            "external_dependencies_count": external_count,
            "unresolved_dependencies_count": unresolved_count,
            "circular_dependencies_count": len(cycles),
            "graph_density": nx.density(nx_graph) if nx_graph.number_of_nodes() > 1 else 0.0,
        }

        return relationships, cycles, metrics

    @classmethod
    def _extract_imports_from_file(cls, full_path: str, language: str) -> List[Dict[str, Any]]:
        imports: List[Dict[str, Any]] = []
        try:
            with open(full_path, "r", encoding="utf-8", errors="replace") as f:
                for idx, line in enumerate(f, start=1):
                    line_str = line.strip()
                    if not line_str or line_str.startswith("//") or line_str.startswith("#"):
                        continue

                    # Java: import pkg.ClassName; or import pkg.*;
                    if language == "java":
                        m = re.match(r"^import\s+(?:static\s+)?([\w\.\*]+)\s*;", line_str)
                        if m:
                            imports.append({"statement": line_str, "target": m.group(1), "line": idx})

                    # Python: import x, from x import y, from .x import y
                    elif language == "python":
                        # Relative import: from .something import or from . import something
                        m_rel = re.match(r"^from\s+\.+([\w]*)\s+import\s+([\w,\s]+)", line_str)
                        if m_rel:
                            rel_target = m_rel.group(1)
                            if rel_target:
                                imports.append({"statement": line_str, "target": rel_target, "line": idx})
                            else:
                                for piece in m_rel.group(2).split(","):
                                    p_clean = piece.strip().split()[0]
                                    if p_clean:
                                        imports.append({"statement": line_str, "target": p_clean, "line": idx})
                        else:
                            m1 = re.match(r"^from\s+([\w\.]+)\s+import", line_str)
                            if m1:
                                imports.append({"statement": line_str, "target": m1.group(1), "line": idx})
                            else:
                                m2 = re.match(r"^import\s+([\w\.,\s]+)", line_str)
                                if m2:
                                    for piece in m2.group(1).split(","):
                                        p_clean = piece.strip().split()[0]
                                        if p_clean:
                                            imports.append({"statement": line_str, "target": p_clean, "line": idx})

                    # JS / TS: import ... from '...'; require('...')
                    elif language in ("javascript", "typescript", "tsx", "jsx"):
                        m = re.match(r"^import\s+.*?from\s+['\"](.*?)['\"]", line_str)
                        if m:
                            imports.append({"statement": line_str, "target": m.group(1), "line": idx})
                        else:
                            m2 = re.match(r"require\(['\"](.*?)['\"]\)", line_str)
                            if m2:
                                imports.append({"statement": line_str, "target": m2.group(1), "line": idx})
        except Exception:
            pass
        return imports

    @classmethod
    def _is_external_import(cls, target_str: str, language: str) -> bool:
        if not target_str:
            return True
        root_pkg = target_str.lstrip(".").split(".")[0].split("/")[0].lower()
        if not root_pkg or root_pkg in cls.EXTERNAL_ROOTS:
            return True
        if language == "java" and (target_str.startswith("java.") or target_str.startswith("javax.")):
            return True
        # JS node modules vs relative
        if language in ("javascript", "typescript", "tsx", "jsx") and not target_str.startswith("."):
            return True
        return False

    @classmethod
    def _resolve_internal_module(cls, target_str: str, modules: List[ComponentData]) -> str:
        """Finds matching module key for a target import string."""
        target_norm = target_str.replace("/", ".").lower().strip().lstrip(".")
        if target_norm.endswith(".*"):
            target_norm = target_norm[:-2]

        for m in modules:
            pkg_name = m.component_name.lower()
            if target_norm == pkg_name or target_norm.startswith(f"{pkg_name}.") or target_norm.split(".")[-1] == pkg_name:
                return m.component_key
            # Check if any file in module matches
            for f in m.metadata.get("files", []):
                base = os.path.splitext(os.path.basename(f))[0].lower()
                if base == target_norm or base == target_norm.split(".")[-1]:
                    return m.component_key
        return ""
