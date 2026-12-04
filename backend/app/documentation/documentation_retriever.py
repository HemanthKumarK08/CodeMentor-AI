import os
import json
import logging
from typing import Dict, Any, List, Optional
from sqlalchemy.orm import Session

from app.models.project import Project
from app.models.repository_file import RepositoryFile
from app.models.repository_symbol import RepositorySymbol
from app.models.architecture import ArchitectureAnalysis, ArchitectureDiagram
from app.rag.retrieval_service import RetrievalService

logger = logging.getLogger("codementor.documentation.retriever")


class DocumentationRetriever:
    """Retrieves and packages bounded context for technical documentation generation."""

    @classmethod
    def retrieve_manifest_info(cls, project_root: str) -> Dict[str, Any]:
        """Inspects build and package manifests to extract actual dependencies and build configurations."""
        info: Dict[str, Any] = {
            "build_tools": [],
            "dependencies": [],
            "package_name": None,
            "version": None,
            "main_entry": None,
        }

        # 1. Java Maven pom.xml
        pom_path = os.path.join(project_root, "pom.xml")
        if os.path.exists(pom_path):
            info["build_tools"].append("Maven")
            try:
                with open(pom_path, "r", encoding="utf-8", errors="replace") as f:
                    content = f.read()
                    import re
                    artifact_matches = re.findall(r"<artifactId>(.*?)</artifactId>", content)
                    if artifact_matches:
                        info["package_name"] = artifact_matches[0]
                        info["dependencies"].extend(artifact_matches[1:15])
            except Exception as e:
                logger.warning(f"Failed to parse pom.xml: {e}")

        # 2. Node.js package.json
        pkg_path = os.path.join(project_root, "package.json")
        if os.path.exists(pkg_path):
            info["build_tools"].append("npm/Node.js")
            try:
                with open(pkg_path, "r", encoding="utf-8", errors="replace") as f:
                    data = json.load(f)
                    info["package_name"] = data.get("name", info["package_name"])
                    info["version"] = data.get("version", info["version"])
                    info["main_entry"] = data.get("main", None)
                    deps = list(data.get("dependencies", {}).keys()) + list(data.get("devDependencies", {}).keys())
                    info["dependencies"].extend(deps[:20])
            except Exception as e:
                logger.warning(f"Failed to parse package.json: {e}")

        # 3. Python pyproject.toml / requirements.txt
        req_path = os.path.join(project_root, "requirements.txt")
        if os.path.exists(req_path):
            info["build_tools"].append("pip")
            try:
                with open(req_path, "r", encoding="utf-8", errors="replace") as f:
                    deps = [line.strip().split("==")[0] for line in f if line.strip() and not line.startswith("#")]
                    info["dependencies"].extend(deps[:20])
            except Exception as e:
                logger.warning(f"Failed to parse requirements.txt: {e}")

        return info

    @classmethod
    def retrieve_ast_symbols(
        cls,
        db: Session,
        project_id: str,
        target_file: Optional[str] = None,
        limit: int = 50,
    ) -> List[Dict[str, Any]]:
        """Retrieves verified AST symbols (classes, functions, methods, routes)."""
        query = db.query(RepositorySymbol).filter(RepositorySymbol.project_id == project_id)
        if target_file:
            query = query.join(RepositoryFile, RepositorySymbol.repository_file_id == RepositoryFile.id).filter(
                RepositoryFile.file_path == target_file
            )

        symbols = query.limit(limit).all()
        return [
            {
                "name": s.symbol_name,
                "kind": s.symbol_type,
                "file_path": s.file.file_path if s.file else "",
                "start_line": s.start_line,
                "end_line": s.end_line,
                "signature": f"{s.symbol_type} {s.symbol_name}",
                "parent_name": s.parent_symbol,
                "documentation": None,
            }
            for s in symbols
        ]

    @classmethod
    def retrieve_architecture_context(cls, db: Session, project_id: str) -> Dict[str, Any]:
        """Retrieves Phase 5 architecture analysis and Mermaid diagrams."""
        arch = (
            db.query(ArchitectureAnalysis)
            .filter(ArchitectureAnalysis.project_id == project_id)
            .order_by(ArchitectureAnalysis.created_at.desc())
            .first()
        )
        if not arch:
            return {}

        diagrams = (
            db.query(ArchitectureDiagram)
            .filter(ArchitectureDiagram.analysis_id == arch.id)
            .all()
        )

        summary = arch.summary_json or {}
        comp_count = summary.get("total_components", len(arch.components) if arch.components else 0)
        rel_count = summary.get("total_relationships", len(arch.relationships) if arch.relationships else 0)
        diag_map = {}
        for d in diagrams:
            source = ""
            if d.diagram_data and isinstance(d.diagram_data, dict):
                source = d.diagram_data.get("mermaid_source", "")
            diag_map[d.diagram_type] = source

        return {
            "summary": summary,
            "component_count": comp_count,
            "relationship_count": rel_count,
            "diagrams": diag_map,
        }

    @classmethod
    def retrieve_files_summary(cls, db: Session, project_id: str, limit: int = 30) -> List[Dict[str, Any]]:
        """Retrieves file listing with language and line counts."""
        files = (
            db.query(RepositoryFile)
            .filter(RepositoryFile.project_id == project_id)
            .order_by(RepositoryFile.line_count.desc())
            .limit(limit)
            .all()
        )
        return [
            {
                "file_path": f.file_path,
                "language": f.language,
                "line_count": f.line_count,
                "size_bytes": f.file_size_bytes,
            }
            for f in files
        ]

    @classmethod
    def retrieve_bounded_context(
        cls,
        db: Session,
        project: Project,
        doc_type: str,
        target_file: Optional[str] = None,
        target_symbol: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Assembles a bounded, grounded context package for the document generator."""
        manifest = cls.retrieve_manifest_info(project.local_path)
        symbols = cls.retrieve_ast_symbols(db, project.id, target_file=target_file, limit=50)
        arch_context = cls.retrieve_architecture_context(db, project.id)
        files = cls.retrieve_files_summary(db, project.id, limit=30)

        # Retrieve relevant semantic code chunks from ChromaDB
        # 3. Retrieve representative code chunks if available
        semantic_chunks: List[str] = []
        try:
            from app.models.code_chunk import CodeChunk
            chunks = (
                db.query(CodeChunk)
                .filter(CodeChunk.project_id == project.id)
                .limit(5)
                .all()
            )
            for c in chunks:
                semantic_chunks.append(
                    f"[{c.file_path}:{c.start_line}-{c.end_line}]\n{c.content}"
                )
        except Exception as e:
            logger.debug(f"CodeChunk retrieval skipped or unavailable: {e}")

        # If a target file is specified, fetch its actual source lines up to 300 lines
        target_source: Optional[str] = None
        if target_file:
            abs_target = os.path.join(project.local_path, target_file)
            if os.path.isfile(abs_target):
                try:
                    with open(abs_target, "r", encoding="utf-8", errors="replace") as f:
                        lines = f.readlines()[:300]
                        target_source = "".join(lines)
                except Exception as e:
                    logger.warning(f"Could not read target file {target_file}: {e}")

        return {
            "project_name": project.name,
            "project_id": project.id,
            "doc_type": doc_type,
            "total_files": project.total_files,
            "total_lines": project.total_lines,
            "manifest": manifest,
            "symbols": symbols,
            "architecture": arch_context,
            "files": files,
            "semantic_chunks": semantic_chunks,
            "target_file": target_file,
            "target_symbol": target_symbol,
            "target_source": target_source,
        }
