from typing import List, Optional, Dict, Any
from fastapi import APIRouter, Depends, Query, Path
from sqlalchemy.orm import Session
from pydantic import BaseModel

from app.database.session import get_db
from app.models.user import User
from app.api.deps import get_current_user
from app.services.architecture_service import ArchitectureService
from app.architecture.architecture_models import (
    ComponentDetailResponse,
    ExplainRequest,
    ExplainResponse,
)

router = APIRouter(prefix="/projects/{project_id}/architecture", tags=["Architecture Visualizer"])


class AnalyzeRequest(BaseModel):
    force_reanalyze: bool = False


@router.post("/analyze")
def trigger_architecture_analysis(
    project_id: str = Path(..., description="UUID of the project"),
    req: AnalyzeRequest = AnalyzeRequest(),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Triggers static architecture analysis for the repository, caching result in MySQL."""
    return ArchitectureService.run_analysis(
        db=db, project_id=project_id, user_id=current_user.id, force_reanalyze=req.force_reanalyze
    )


@router.get("/status")
def get_architecture_status(
    project_id: str = Path(..., description="UUID of the project"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Retrieves the analysis status and version for the project."""
    return ArchitectureService.get_status(db=db, project_id=project_id, user_id=current_user.id)


@router.get("/overview")
def get_architecture_overview(
    project_id: str = Path(..., description="UUID of the project"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Retrieves high-level architecture metrics, detected tiers, circular dependencies, and entry points."""
    return ArchitectureService.get_overview(db=db, project_id=project_id, user_id=current_user.id)


@router.get("/modules")
def get_architecture_modules(
    project_id: str = Path(..., description="UUID of the project"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Retrieves detected packages and modules."""
    return ArchitectureService.get_components(
        db=db, project_id=project_id, user_id=current_user.id, component_type="package"
    ) or ArchitectureService.get_components(
        db=db, project_id=project_id, user_id=current_user.id, component_type="module"
    )


@router.get("/dependencies")
def get_architecture_dependencies(
    project_id: str = Path(..., description="UUID of the project"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Retrieves module dependency graph diagram and edge details."""
    return ArchitectureService.get_diagram(
        db=db, project_id=project_id, user_id=current_user.id, diagram_type="module_dependencies"
    )


@router.get("/classes")
def get_architecture_classes(
    project_id: str = Path(..., description="UUID of the project"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Retrieves class hierarchy components and relationships."""
    return ArchitectureService.get_diagram(
        db=db, project_id=project_id, user_id=current_user.id, diagram_type="class_diagram"
    )


@router.get("/call-graph")
def get_architecture_call_graph(
    project_id: str = Path(..., description="UUID of the project"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Retrieves function call graph diagram with entry point indicators."""
    return ArchitectureService.get_diagram(
        db=db, project_id=project_id, user_id=current_user.id, diagram_type="call_graph"
    )


@router.get("/data-flow")
def get_architecture_data_flow(
    project_id: str = Path(..., description="UUID of the project"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Retrieves data movement and state persistence flow."""
    return ArchitectureService.get_diagram(
        db=db, project_id=project_id, user_id=current_user.id, diagram_type="data_flow"
    )


@router.get("/api-routes")
def get_architecture_api_routes(
    project_id: str = Path(..., description="UUID of the project"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Retrieves backend API route architecture (FastAPI / Express)."""
    return ArchitectureService.get_diagram(
        db=db, project_id=project_id, user_id=current_user.id, diagram_type="api_routes"
    )


@router.get("/database")
def get_architecture_database(
    project_id: str = Path(..., description="UUID of the project"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Retrieves database entity relationship diagram for SQL schemas."""
    return ArchitectureService.get_diagram(
        db=db, project_id=project_id, user_id=current_user.id, diagram_type="database_er"
    )


@router.get("/diagrams/{diagram_type}")
def get_architecture_diagram(
    project_id: str = Path(..., description="UUID of the project"),
    diagram_type: str = Path(..., description="Type of diagram requested"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Retrieves a specific validated Mermaid.js diagram and associated node models."""
    return ArchitectureService.get_diagram(
        db=db, project_id=project_id, user_id=current_user.id, diagram_type=diagram_type
    )


@router.get("/components/{component_id}")
def get_component_detail(
    project_id: str = Path(..., description="UUID of the project"),
    component_id: str = Path(..., description="ID or key of the selected component"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ComponentDetailResponse:
    """Retrieves detailed dependencies, metrics, and source evidence for a specific component."""
    return ArchitectureService.get_component_detail(
        db=db, project_id=project_id, user_id=current_user.id, component_id_or_key=component_id
    )


@router.post("/explain")
def explain_architecture(
    project_id: str = Path(..., description="UUID of the project"),
    req: ExplainRequest = ExplainRequest(),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ExplainResponse:
    """Generates an evidence-grounded architectural explanation using Google Gemini API."""
    return ArchitectureService.explain_architecture(
        db=db, project_id=project_id, user_id=current_user.id, req=req
    )


@router.delete("")
def delete_architecture_analysis(
    project_id: str = Path(..., description="UUID of the project"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Deletes cached architecture analysis results only (preserves repository files and vector index)."""
    return ArchitectureService.delete_analysis(db=db, project_id=project_id, user_id=current_user.id)
