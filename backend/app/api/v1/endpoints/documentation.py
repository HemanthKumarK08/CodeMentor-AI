from typing import List, Optional
from fastapi import APIRouter, Depends, Query, Path, HTTPException, status
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.models.user import User
from app.api.deps import get_current_user
from app.documentation.documentation_service import DocumentationService
from app.documentation.documentation_schemas import (
    DocDetailResponse,
    DocExportResponse,
    DocSummaryResponse,
    DocVersionResponse,
    GenerateDocRequest,
)

router = APIRouter(prefix="/projects/{project_id}/documentation", tags=["Documentation Generator"])


@router.post("/generate", response_model=DocDetailResponse)
def generate_documentation(
    project_id: str = Path(..., description="UUID of the project"),
    req: GenerateDocRequest = GenerateDocRequest(),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Generates grounded technical documentation (README, API, Architecture, Code, Database, TDD)."""
    return DocumentationService.generate_documentation(
        db=db, project_id=project_id, user_id=current_user.id, req=req
    )


@router.get("", response_model=List[DocSummaryResponse])
def list_documents(
    project_id: str = Path(..., description="UUID of the project"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Lists all generated documents for the project."""
    return DocumentationService.list_documents(db=db, project_id=project_id, user_id=current_user.id)


@router.get("/{document_id}", response_model=DocDetailResponse)
def get_document_detail(
    project_id: str = Path(..., description="UUID of the project"),
    document_id: str = Path(..., description="UUID of the document"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Retrieves full document Markdown content, citations, and validation metadata."""
    return DocumentationService.get_document(
        db=db, project_id=project_id, user_id=current_user.id, doc_id=document_id
    )


@router.get("/{document_id}/versions", response_model=List[DocVersionResponse])
def list_document_versions(
    project_id: str = Path(..., description="UUID of the project"),
    document_id: str = Path(..., description="UUID of the document"),
    doc_type: str = Query("README", description="Document type to list revisions for"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Lists historical versions of a document type for comparison."""
    return DocumentationService.list_versions(
        db=db, project_id=project_id, user_id=current_user.id, doc_type=doc_type
    )


@router.get("/{document_id}/export", response_model=DocExportResponse)
def export_document(
    project_id: str = Path(..., description="UUID of the project"),
    document_id: str = Path(..., description="UUID of the document"),
    format: str = Query("markdown", description="Export format: markdown or html"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Prepares a downloadable export artifact in Markdown or sanitized HTML."""
    return DocumentationService.export_document(
        db=db, project_id=project_id, user_id=current_user.id, doc_id=document_id, export_format=format
    )


@router.delete("/{document_id}")
def delete_document(
    project_id: str = Path(..., description="UUID of the project"),
    document_id: str = Path(..., description="UUID of the document"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Deletes a generated document record."""
    return DocumentationService.delete_document(
        db=db, project_id=project_id, user_id=current_user.id, doc_id=document_id
    )
