import logging
from typing import Optional, Dict, Any, List
from sqlalchemy.orm import Session
from fastapi import HTTPException, status

from app.models.project import Project
from app.models.repository_file import RepositoryFile
from app.models.repository_symbol import RepositorySymbol
from app.models.architecture import ArchitectureAnalysis, ArchitectureDiagram
from app.architecture.architecture_analyzer import ArchitectureAnalyzer
from app.architecture.architecture_repository import ArchitectureRepository
from app.architecture.architecture_models import (
    ArchitectureAnalysisResult,
    ComponentDetailResponse,
    DiagramData,
    ExplainRequest,
    ExplainResponse,
    CitationItem,
)
from app.ai.gemini_client import GeminiClient

logger = logging.getLogger("codementor.architecture.service")


class ArchitectureService:
    """Coordinates architecture analysis execution, retrieval, and AI explanation generation."""

    @classmethod
    def verify_project_access(cls, db: Session, project_id: str, user_id: int) -> Project:
        project = db.query(Project).filter(Project.id == project_id).first()
        if not project:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found.")
        if project.user_id != user_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied. You do not own this project.",
            )
        return project

    @classmethod
    def run_analysis(
        cls, db: Session, project_id: str, user_id: int, force_reanalyze: bool = False
    ) -> Dict[str, Any]:
        project = cls.verify_project_access(db, project_id, user_id)

        # Return cached analysis if valid and not forcing rebuild
        if not force_reanalyze:
            existing = ArchitectureRepository.get_latest_analysis(db, project_id)
            if existing and existing.status == "COMPLETED":
                return {
                    "analysis_id": existing.id,
                    "project_id": project_id,
                    "status": existing.status,
                    "version": existing.analysis_version,
                    "started_at": existing.started_at.isoformat() if existing.started_at else None,
                    "completed_at": existing.completed_at.isoformat() if existing.completed_at else None,
                    "metrics": (existing.summary_json or {}).get("metrics", {}),
                }

        # Gather repository files and symbols
        files = db.query(RepositoryFile).filter(RepositoryFile.project_id == project_id).all()
        symbols = db.query(RepositorySymbol).filter(RepositorySymbol.project_id == project_id).all()

        try:
            result = ArchitectureAnalyzer.analyze_repository(
                project_id=project_id,
                files=files,
                root_path=project.local_path,
                symbols=symbols,
            )
            analysis = ArchitectureRepository.save_analysis(db, project_id, user_id, result)

            return {
                "analysis_id": analysis.id,
                "project_id": project_id,
                "status": analysis.status,
                "version": analysis.analysis_version,
                "started_at": analysis.started_at.isoformat() if analysis.started_at else None,
                "completed_at": analysis.completed_at.isoformat() if analysis.completed_at else None,
                "metrics": result.metrics.model_dump(),
            }
        except Exception as e:
            logger.exception(f"Architecture analysis failed for project {project_id}: {e}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Architecture analysis failed: {str(e)}",
            )

    @classmethod
    def get_status(cls, db: Session, project_id: str, user_id: int) -> Dict[str, Any]:
        cls.verify_project_access(db, project_id, user_id)
        latest = ArchitectureRepository.get_latest_analysis(db, project_id)
        if not latest:
            return {"status": "NOT_ANALYZED", "project_id": project_id}

        return {
            "analysis_id": latest.id,
            "project_id": project_id,
            "status": latest.status,
            "version": latest.analysis_version,
            "started_at": latest.started_at.isoformat() if latest.started_at else None,
            "completed_at": latest.completed_at.isoformat() if latest.completed_at else None,
            "metrics": (latest.summary_json or {}).get("metrics", {}),
        }

    @classmethod
    def get_overview(cls, db: Session, project_id: str, user_id: int) -> Dict[str, Any]:
        cls.verify_project_access(db, project_id, user_id)
        latest = ArchitectureRepository.get_latest_analysis(db, project_id)
        if not latest:
            # Trigger initial analysis automatically
            cls.run_analysis(db, project_id, user_id)
            latest = ArchitectureRepository.get_latest_analysis(db, project_id)

        summary = latest.summary_json or {}
        return {
            "analysis_id": latest.id,
            "project_id": project_id,
            "metrics": summary.get("metrics", {}),
            "tiers": summary.get("tiers", {}),
            "circular_dependencies": summary.get("circular_dependencies", []),
            "entry_points": summary.get("entry_points", []),
        }

    @classmethod
    def get_diagram(cls, db: Session, project_id: str, user_id: int, diagram_type: str) -> Dict[str, Any]:
        cls.verify_project_access(db, project_id, user_id)
        latest = ArchitectureRepository.get_latest_analysis(db, project_id)
        if not latest:
            cls.run_analysis(db, project_id, user_id)
            latest = ArchitectureRepository.get_latest_analysis(db, project_id)

        diag = ArchitectureRepository.get_diagram(db, latest.id, diagram_type)
        if not diag:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Diagram type '{diagram_type}' not found for this project.",
            )

        data = diag.diagram_data or {}
        return data

    @classmethod
    def get_components(
        cls, db: Session, project_id: str, user_id: int, component_type: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        cls.verify_project_access(db, project_id, user_id)
        latest = ArchitectureRepository.get_latest_analysis(db, project_id)
        if not latest:
            return []

        comps = ArchitectureRepository.get_components(db, latest.id, component_type)
        return [
            {
                "id": c.id,
                "component_key": c.component_key,
                "component_name": c.component_name,
                "component_type": c.component_type,
                "file_path": c.file_path,
                "start_line": c.start_line,
                "end_line": c.end_line,
                "description": c.description,
                "confidence": c.confidence,
                "metadata": c.metadata_json or {},
            }
            for c in comps
        ]

    @classmethod
    def get_component_detail(
        cls, db: Session, project_id: str, user_id: int, component_id_or_key: str
    ) -> ComponentDetailResponse:
        cls.verify_project_access(db, project_id, user_id)
        latest = ArchitectureRepository.get_latest_analysis(db, project_id)
        if not latest:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No architecture analysis found.")

        detail = ArchitectureRepository.get_component_detail(db, latest.id, component_id_or_key)
        if not detail:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Component not found.")
        return detail

    @classmethod
    def delete_analysis(cls, db: Session, project_id: str, user_id: int) -> Dict[str, Any]:
        cls.verify_project_access(db, project_id, user_id)
        deleted = ArchitectureRepository.delete_analysis(db, project_id)
        return {"status": "DELETED", "project_id": project_id, "deleted": deleted}

    @classmethod
    def explain_architecture(
        cls, db: Session, project_id: str, user_id: int, req: ExplainRequest
    ) -> ExplainResponse:
        project = cls.verify_project_access(db, project_id, user_id)
        latest = ArchitectureRepository.get_latest_analysis(db, project_id)
        if not latest:
            cls.run_analysis(db, project_id, user_id)
            latest = ArchitectureRepository.get_latest_analysis(db, project_id)

        # Build focused architecture context
        summary = latest.summary_json or {}
        metrics = summary.get("metrics", {})
        tiers = summary.get("tiers", {})

        selected_comp: Optional[ComponentDetailResponse] = None
        if req.component_key:
            selected_comp = ArchitectureRepository.get_component_detail(db, latest.id, req.component_key)

        # Fetch representative citations
        citations: List[CitationItem] = []
        if selected_comp and selected_comp.file_path:
            citations.append(
                CitationItem(
                    file_path=selected_comp.file_path,
                    start_line=selected_comp.start_line,
                    end_line=selected_comp.end_line,
                    symbol_name=selected_comp.component_name,
                )
            )

        # Assemble prompt for Gemini
        system_prompt = (
            "You are CodeMentor AI's Principal Architecture Engineer. "
            "Explain codebase architecture accurately and concisely using ONLY the provided verified static graph evidence. "
            "Do NOT fabricate classes, endpoints, or execution paths that are not in the context. "
            "Structure your response with: 1) Executive Summary, 2) Component Responsibilities, "
            "3) Inter-Component Relationships & Data Movement, and 4) Citations."
        )

        context_lines = [
            f"Project Name: {project.name}",
            f"Total Modules: {metrics.get('total_modules', 0)}",
            f"Total Classes: {metrics.get('total_classes', 0)}",
            f"Architectural Tiers Detected: {list(tiers.keys())}",
            f"Entry Points: {[ep.get('component_name') for ep in summary.get('entry_points', [])]}",
        ]
        if selected_comp:
            context_lines.extend(
                [
                    f"\nSelected Component: {selected_comp.component_name} ({selected_comp.component_type})",
                    f"File: {selected_comp.file_path} (Lines {selected_comp.start_line}-{selected_comp.end_line})",
                    f"Description: {selected_comp.description}",
                    f"Incoming Dependencies: {[d.get('component_name') for d in selected_comp.incoming_dependencies]}",
                    f"Outgoing Dependencies: {[d.get('component_name') for d in selected_comp.outgoing_dependencies]}",
                ]
            )

        user_prompt = f"Architecture Evidence:\n" + "\n".join(context_lines) + f"\n\nQuestion: {req.query}"

        try:
            gemini = GeminiClient()
            response = gemini.generate_response(
                prompt=user_prompt,
                system_instruction=system_prompt,
                temperature=0.2,
                max_output_tokens=1000,
            )
            explanation_text = response.content

            summary_text = (
                f"Analysis for `{selected_comp.component_name}`: "
                f"{len(selected_comp.incoming_dependencies)} incoming and {len(selected_comp.outgoing_dependencies)} outgoing dependencies."
                if selected_comp
                else f"Architecture summary across {metrics.get('total_modules', 0)} modules and {metrics.get('total_classes', 0)} classes."
            )

            components_involved = [selected_comp.component_name] if selected_comp else list(tiers.keys())

            return ExplainResponse(
                summary=summary_text,
                components_involved=components_involved,
                explanation=explanation_text,
                citations=citations,
                confidence=0.95,
            )
        except Exception as e:
            logger.warning(f"Gemini AI explanation failed or fallback: {e}")
            # Deterministic fallback using verified graph metadata
            if selected_comp:
                fallback_exp = (
                    f"### Component Architecture: `{selected_comp.component_name}`\n\n"
                    f"- **Type:** {selected_comp.component_type.title()}\n"
                    f"- **Source:** `{selected_comp.file_path}` (Lines {selected_comp.start_line}–{selected_comp.end_line})\n"
                    f"- **Role:** {selected_comp.description}\n\n"
                    f"#### Structural Dependencies:\n"
                    f"- **Incoming Dependents:** {', '.join([d.get('component_name') for d in selected_comp.incoming_dependencies]) or 'None (Root / Controller)'}\n"
                    f"- **Outgoing Dependencies:** {', '.join([d.get('component_name') for d in selected_comp.outgoing_dependencies]) or 'None (Leaf Entity / Value Object)'}\n"
                )
            else:
                fallback_exp = (
                    f"### System Architecture Overview: `{project.name}`\n\n"
                    f"The project is structured into {metrics.get('total_modules', 0)} modules across {len(tiers)} architectural tiers:\n"
                    + "\n".join([f"- **{t.title()} Tier:** {', '.join(mods)}" for t, mods in tiers.items()])
                    + f"\n\n- **Total Classes:** {metrics.get('total_classes', 0)}\n"
                    + f"- **Circular Dependencies:** {metrics.get('circular_dependencies_count', 0)}\n"
                )

            return ExplainResponse(
                summary="Architecture explanation based on static analysis graph evidence.",
                components_involved=[selected_comp.component_name] if selected_comp else list(tiers.keys()),
                explanation=fallback_exp,
                citations=citations,
                confidence=0.9,
                limitations="Generated from verified static AST graph metadata.",
            )
