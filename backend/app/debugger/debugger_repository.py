import uuid
from datetime import datetime
from typing import List, Optional, Dict, Any
from sqlalchemy.orm import Session
from sqlalchemy import desc

from app.models.debugger import (
    DebuggingSession,
    DebuggingIssue,
    DebuggingPatch,
    DebuggingModification,
    DebuggingTestRun,
)
from app.debugger.debugger_schemas import IssueItem, PatchItem


class DebuggerRepository:
    """Encapsulates database operations for Phase 6 debugging sessions, issues, patches, and test runs."""

    @staticmethod
    def create_session(
        db: Session,
        project_id: str,
        user_id: int,
        title: str = "Static Code Audit",
        summary_json: Optional[Dict[str, Any]] = None,
    ) -> DebuggingSession:
        session = DebuggingSession(
            id=str(uuid.uuid4()),
            project_id=project_id,
            user_id=user_id,
            status="ACTIVE",
            session_title=title,
            summary_json=summary_json or {},
        )
        db.add(session)
        db.commit()
        db.refresh(session)
        return session

    @staticmethod
    def get_session(db: Session, session_id: str) -> Optional[DebuggingSession]:
        return db.query(DebuggingSession).filter(DebuggingSession.id == session_id).first()

    @staticmethod
    def get_latest_session(db: Session, project_id: str) -> Optional[DebuggingSession]:
        return (
            db.query(DebuggingSession)
            .filter(DebuggingSession.project_id == project_id)
            .order_by(desc(DebuggingSession.created_at))
            .first()
        )

    @staticmethod
    def list_sessions(db: Session, project_id: str) -> List[DebuggingSession]:
        return (
            db.query(DebuggingSession)
            .filter(DebuggingSession.project_id == project_id)
            .order_by(desc(DebuggingSession.created_at))
            .all()
        )

    @staticmethod
    def save_issues(
        db: Session,
        session_id: str,
        project_id: str,
        issues: List[IssueItem],
    ) -> List[DebuggingIssue]:
        db_issues = []
        for item in issues:
            issue_id = item.id or str(uuid.uuid4())
            db_issue = DebuggingIssue(
                id=issue_id,
                session_id=session_id,
                project_id=project_id,
                issue_type=item.issue_type,
                severity=item.severity,
                confidence=item.confidence,
                title=item.title,
                description=item.description,
                file_path=item.file_path,
                start_line=item.start_line,
                end_line=item.end_line,
                evidence_json=item.evidence or {},
                status="OPEN",
            )
            db.add(db_issue)
            db_issues.append(db_issue)

        db.commit()
        return db_issues

    @staticmethod
    def get_issues(
        db: Session,
        session_id: str,
        status_filter: Optional[str] = None,
    ) -> List[DebuggingIssue]:
        query = db.query(DebuggingIssue).filter(DebuggingIssue.session_id == session_id)
        if status_filter:
            query = query.filter(DebuggingIssue.status == status_filter)
        return query.order_by(DebuggingIssue.severity.asc(), DebuggingIssue.file_path.asc()).all()

    @staticmethod
    def get_issue(db: Session, issue_id: str) -> Optional[DebuggingIssue]:
        return db.query(DebuggingIssue).filter(DebuggingIssue.id == issue_id).first()

    @staticmethod
    def update_issue_status(db: Session, issue_id: str, new_status: str) -> Optional[DebuggingIssue]:
        issue = db.query(DebuggingIssue).filter(DebuggingIssue.id == issue_id).first()
        if issue:
            issue.status = new_status
            db.commit()
            db.refresh(issue)
        return issue

    @staticmethod
    def save_patch(
        db: Session,
        patch: PatchItem,
        session_id: str,
        project_id: str,
    ) -> DebuggingPatch:
        patch_id = patch.id or str(uuid.uuid4())
        db_patch = DebuggingPatch(
            id=patch_id,
            session_id=session_id,
            issue_id=patch.issue_id or str(uuid.uuid4()),
            project_id=project_id,
            file_path=patch.file_path,
            original_hash=patch.original_hash,
            original_content=patch.original_content,
            proposed_content=patch.proposed_content,
            start_line=patch.start_line,
            end_line=patch.end_line,
            patch_metadata={
                "explanation": patch.explanation,
                "side_effects": patch.side_effects,
                "suggested_tests": patch.suggested_tests,
            },
            validation_status=patch.validation_status,
            approval_status=patch.approval_status,
        )
        db.add(db_patch)
        db.commit()
        db.refresh(db_patch)
        return db_patch

    @staticmethod
    def get_patch(db: Session, patch_id: str) -> Optional[DebuggingPatch]:
        return db.query(DebuggingPatch).filter(DebuggingPatch.id == patch_id).first()

    @staticmethod
    def list_patches(db: Session, session_id: str) -> List[DebuggingPatch]:
        return (
            db.query(DebuggingPatch)
            .filter(DebuggingPatch.session_id == session_id)
            .order_by(desc(DebuggingPatch.created_at))
            .all()
        )

    @staticmethod
    def update_patch_status(
        db: Session,
        patch_id: str,
        approval_status: str,
        applied_at: Optional[datetime] = None,
        validation_status: Optional[str] = None,
    ) -> Optional[DebuggingPatch]:
        patch = db.query(DebuggingPatch).filter(DebuggingPatch.id == patch_id).first()
        if patch:
            patch.approval_status = approval_status
            if applied_at:
                patch.applied_at = applied_at
            if validation_status:
                patch.validation_status = validation_status
            db.commit()
            db.refresh(patch)
        return patch

    @staticmethod
    def record_modification(
        db: Session,
        project_id: str,
        patch_id: str,
        file_path: str,
        original_hash: str,
        updated_hash: str,
        backup_reference: str,
    ) -> DebuggingModification:
        mod = DebuggingModification(
            id=str(uuid.uuid4()),
            project_id=project_id,
            patch_id=patch_id,
            file_path=file_path,
            original_hash=original_hash,
            updated_hash=updated_hash,
            backup_reference=backup_reference,
            modification_status="APPLIED",
        )
        db.add(mod)
        db.commit()
        db.refresh(mod)
        return mod

    @staticmethod
    def get_modifications_for_project(db: Session, project_id: str) -> List[DebuggingModification]:
        return (
            db.query(DebuggingModification)
            .filter(DebuggingModification.project_id == project_id)
            .order_by(desc(DebuggingModification.created_at))
            .all()
        )

    @staticmethod
    def get_modification_by_patch(db: Session, patch_id: str) -> Optional[DebuggingModification]:
        return (
            db.query(DebuggingModification)
            .filter(DebuggingModification.patch_id == patch_id)
            .order_by(desc(DebuggingModification.created_at))
            .first()
        )

    @staticmethod
    def record_test_run(
        db: Session,
        session_id: str,
        project_id: str,
        command: str,
        approval_status: str,
        execution_status: str,
        output: Optional[str] = None,
        error_output: Optional[str] = None,
        started_at: Optional[datetime] = None,
        completed_at: Optional[datetime] = None,
    ) -> DebuggingTestRun:
        run = DebuggingTestRun(
            id=str(uuid.uuid4()),
            session_id=session_id,
            project_id=project_id,
            command=command,
            approval_status=approval_status,
            execution_status=execution_status,
            output=output,
            error_output=error_output,
            started_at=started_at or datetime.utcnow(),
            completed_at=completed_at or datetime.utcnow(),
        )
        db.add(run)
        db.commit()
        db.refresh(run)
        return run

    @staticmethod
    def list_test_runs(db: Session, session_id: str) -> List[DebuggingTestRun]:
        return (
            db.query(DebuggingTestRun)
            .filter(DebuggingTestRun.session_id == session_id)
            .order_by(desc(DebuggingTestRun.started_at))
            .all()
        )
