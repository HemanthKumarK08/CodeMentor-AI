import uuid
import logging
from datetime import datetime
from typing import List, Optional, Dict, Any
from fastapi import HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import desc

from app.models.project import Project
from app.models.documentation import GeneratedDocument
from app.documentation.documentation_schemas import (
    CitationItem,
    DocDetailResponse,
    DocExportResponse,
    DocSummaryResponse,
    DocVersionResponse,
    GenerateDocRequest,
)
from app.documentation.documentation_retriever import DocumentationRetriever
from app.documentation.documentation_generator import DocumentationGenerator
from app.documentation.documentation_validator import DocumentationValidator
from app.documentation.documentation_exporter import DocumentationExporter

logger = logging.getLogger("codementor.documentation.service")


class DocumentationService:
    """Orchestrates technical documentation generation, validation, versioning, and export."""

    @classmethod
    def verify_project_access(cls, db: Session, project_id: str, user_id: int) -> Project:
        """Verifies that the target project exists and belongs to the authenticated user."""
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
    def generate_documentation(
        cls,
        db: Session,
        project_id: str,
        user_id: int,
        req: GenerateDocRequest,
    ) -> DocDetailResponse:
        """Assembles context, generates grounded documentation, validates claims, and persists version."""
        project = cls.verify_project_access(db, project_id, user_id)

        # 1. Retrieve bounded context
        context = DocumentationRetriever.retrieve_bounded_context(
            db=db,
            project=project,
            doc_type=req.doc_type,
            target_file=req.target_file,
            target_symbol=req.target_symbol,
        )

        # 2. Generate content via Gemini (or deterministic fallback)
        content_markdown = DocumentationGenerator.generate(
            context=context,
            doc_type=req.doc_type,
            options=req.options,
        )

        # 3. Validate claims, citations, and syntax
        known_files = [f["file_path"] for f in context.get("files", [])]
        known_symbols = [s["name"] for s in context.get("symbols", [])]
        confidence_score, citations, warnings = DocumentationValidator.validate_document(
            project_root=project.local_path,
            content_markdown=content_markdown,
            known_files=known_files,
            known_symbols=known_symbols,
        )

        # 4. Determine next sequential version for this document type
        latest_doc = (
            db.query(GeneratedDocument)
            .filter(
                GeneratedDocument.project_id == project_id,
                GeneratedDocument.doc_type == req.doc_type,
            )
            .order_by(desc(GeneratedDocument.version))
            .first()
        )
        next_version = (latest_doc.version + 1) if latest_doc else 1

        title = f"{project.name} - {req.doc_type} (v{next_version})"
        if req.target_file:
            title = f"{project.name} - {req.target_file} Documentation (v{next_version})"

        # 5. Persist to database
        db_doc = GeneratedDocument(
            id=str(uuid.uuid4()),
            project_id=project_id,
            user_id=user_id,
            doc_type=req.doc_type,
            title=title,
            content_markdown=content_markdown,
            version=next_version,
            generation_metadata={
                "options": req.options.model_dump(),
                "target_file": req.target_file,
                "target_symbol": req.target_symbol,
                "confidence_score": confidence_score,
                "citations": [c.model_dump() for c in citations],
                "warnings": warnings,
            },
        )
        db.add(db_doc)
        db.commit()
        db.refresh(db_doc)

        return DocDetailResponse(
            id=db_doc.id,
            project_id=project_id,
            doc_type=db_doc.doc_type,
            title=db_doc.title,
            content_markdown=db_doc.content_markdown,
            version=db_doc.version,
            confidence_score=confidence_score,
            citations=citations,
            warnings=warnings,
            created_at=db_doc.created_at.isoformat(),
            updated_at=db_doc.updated_at.isoformat(),
        )

    @classmethod
    def list_documents(cls, db: Session, project_id: str, user_id: int) -> List[DocSummaryResponse]:
        """Lists generated documents for a project."""
        cls.verify_project_access(db, project_id, user_id)
        docs = (
            db.query(GeneratedDocument)
            .filter(GeneratedDocument.project_id == project_id)
            .order_by(desc(GeneratedDocument.created_at))
            .all()
        )
        return [
            DocSummaryResponse(
                id=d.id,
                project_id=d.project_id,
                doc_type=d.doc_type,
                title=d.title,
                version=d.version,
                created_at=d.created_at.isoformat(),
                updated_at=d.updated_at.isoformat(),
            )
            for d in docs
        ]

    @classmethod
    def get_document(cls, db: Session, project_id: str, user_id: int, doc_id: str) -> DocDetailResponse:
        """Retrieves a single document with metadata and citations."""
        cls.verify_project_access(db, project_id, user_id)
        doc = (
            db.query(GeneratedDocument)
            .filter(GeneratedDocument.id == doc_id, GeneratedDocument.project_id == project_id)
            .first()
        )
        if not doc:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")

        meta = doc.generation_metadata or {}
        raw_citations = meta.get("citations", [])
        citations = [
            CitationItem(
                file_path=c["file_path"],
                start_line=c["start_line"],
                end_line=c["end_line"],
                symbol_name=c.get("symbol_name"),
            )
            for c in raw_citations
        ]

        return DocDetailResponse(
            id=doc.id,
            project_id=doc.project_id,
            doc_type=doc.doc_type,
            title=doc.title,
            content_markdown=doc.content_markdown,
            version=doc.version,
            confidence_score=meta.get("confidence_score", 0.95),
            citations=citations,
            warnings=meta.get("warnings", []),
            created_at=doc.created_at.isoformat(),
            updated_at=doc.updated_at.isoformat(),
        )

    @classmethod
    def list_versions(cls, db: Session, project_id: str, user_id: int, doc_type: str) -> List[DocVersionResponse]:
        """Lists historical versions of a document type for comparison."""
        cls.verify_project_access(db, project_id, user_id)
        docs = (
            db.query(GeneratedDocument)
            .filter(
                GeneratedDocument.project_id == project_id,
                GeneratedDocument.doc_type == doc_type.upper(),
            )
            .order_by(desc(GeneratedDocument.version))
            .all()
        )
        return [
            DocVersionResponse(
                id=d.id,
                version=d.version,
                doc_type=d.doc_type,
                title=d.title,
                created_at=d.created_at.isoformat(),
            )
            for d in docs
        ]

    @classmethod
    def export_document(
        cls,
        db: Session,
        project_id: str,
        user_id: int,
        doc_id: str,
        export_format: str = "markdown",
    ) -> DocExportResponse:
        """Prepares a downloadable export in Markdown or sanitized HTML."""
        doc = cls.get_document(db, project_id, user_id, doc_id)

        if export_format.lower() == "html":
            exp = DocumentationExporter.export_html(doc.title, doc.content_markdown)
        else:
            exp = DocumentationExporter.export_markdown(doc.title, doc.content_markdown)

        return DocExportResponse(
            document_id=doc.id,
            format=exp["format"],
            filename=exp["filename"],
            content=exp["content"],
            mime_type=exp["mime_type"],
        )

    @classmethod
    def delete_document(cls, db: Session, project_id: str, user_id: int, doc_id: str) -> Dict[str, Any]:
        """Deletes a generated document record."""
        cls.verify_project_access(db, project_id, user_id)
        doc = (
            db.query(GeneratedDocument)
            .filter(GeneratedDocument.id == doc_id, GeneratedDocument.project_id == project_id)
            .first()
        )
        if not doc:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")

        db.delete(doc)
        db.commit()
        return {"status": "DELETED", "document_id": doc_id}
