from typing import List, Optional, Dict, Any
from fastapi import APIRouter, Depends, Query, Path, HTTPException, status
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.models.user import User
from app.api.deps import get_current_user
from app.services.debugger_service import DebuggerService
from app.debugger.debugger_repository import DebuggerRepository
from app.debugger.debugger_schemas import (
    AnalyzeRequest,
    AnalyzeResponse,
    ApplyPatchRequest,
    ApplyPatchResponse,
    DebuggerDashboardMetrics,
    ExplainBugRequest,
    ExplainBugResponse,
    FixGenerateRequest,
    IssueItem,
    PatchItem,
    RollbackRequest,
    RollbackResponse,
    StackTraceAnalysisRequest,
    StackTraceAnalysisResponse,
    TestExecuteRequest,
    TestExecuteResponse,
    TestPreviewResponse,
    ValidatePatchResponse,
)

router = APIRouter(prefix="/projects/{project_id}/debugger", tags=["AI Debugger"])


@router.get("/metrics", response_model=DebuggerDashboardMetrics)
def get_debugger_metrics(
    project_id: str = Path(..., description="UUID of the project"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Retrieve high-level debugger metrics: issue counts, fixed count, pending fixes."""
    return DebuggerService.get_dashboard_metrics(db=db, project_id=project_id, user_id=current_user.id)


@router.post("/analyze", response_model=AnalyzeResponse)
def trigger_static_analysis(
    project_id: str = Path(..., description="UUID of the project"),
    req: AnalyzeRequest = AnalyzeRequest(),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Runs static code defect and vulnerability analysis across repository files."""
    return DebuggerService.run_static_analysis(
        db=db,
        project_id=project_id,
        user_id=current_user.id,
        file_path=req.file_path,
        severity_threshold=req.severity_threshold,
    )


@router.get("/issues", response_model=List[IssueItem])
def list_issues(
    project_id: str = Path(..., description="UUID of the project"),
    session_id: Optional[str] = Query(None, description="Optional debugging session ID"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Lists detected code issues, defects, and stack trace failures."""
    return DebuggerService.list_issues(
        db=db, project_id=project_id, user_id=current_user.id, session_id=session_id
    )


@router.get("/issues/{issue_id}", response_model=IssueItem)
def get_issue_detail(
    project_id: str = Path(..., description="UUID of the project"),
    issue_id: str = Path(..., description="UUID of the issue"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Retrieves specific issue details, code evidence, and location."""
    DebuggerService.verify_project_access(db, project_id, current_user.id)
    issue = DebuggerRepository.get_issue(db, issue_id)
    if not issue or issue.project_id != project_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Issue not found.")
    return IssueItem(
        id=issue.id,
        session_id=issue.session_id,
        title=issue.title,
        issue_type=issue.issue_type,
        severity=issue.severity,
        confidence=issue.confidence,
        file_path=issue.file_path,
        start_line=issue.start_line,
        end_line=issue.end_line,
        description=issue.description or "",
        status=issue.status,
        evidence=issue.evidence_json or {},
    )


@router.post("/stacktrace/analyze", response_model=StackTraceAnalysisResponse)
def analyze_stacktrace(
    project_id: str = Path(..., description="UUID of the project"),
    req: StackTraceAnalysisRequest = ...,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Parses a raw runtime stack trace and matches frames to repository files with line-level context."""
    return DebuggerService.analyze_stacktrace(
        db=db, project_id=project_id, user_id=current_user.id, req=req
    )


@router.post("/explain", response_model=ExplainBugResponse)
def explain_bug(
    project_id: str = Path(..., description="UUID of the project"),
    req: ExplainBugRequest = ExplainBugRequest(),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Generates grounded root cause explanation and fix recommendations using Google Gemini."""
    return DebuggerService.explain_bug(
        db=db, project_id=project_id, user_id=current_user.id, req=req
    )


@router.post("/fixes/generate", response_model=PatchItem)
def generate_fix(
    project_id: str = Path(..., description="UUID of the project"),
    req: FixGenerateRequest = FixGenerateRequest(),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Generates a surgical patch for the specified defect or file range."""
    return DebuggerService.generate_patch(
        db=db, project_id=project_id, user_id=current_user.id, req=req
    )


@router.get("/fixes/{patch_id}", response_model=PatchItem)
def get_fix_detail(
    project_id: str = Path(..., description="UUID of the project"),
    patch_id: str = Path(..., description="UUID of the patch"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Retrieves proposed patch details, original content, and replacement code."""
    DebuggerService.verify_project_access(db, project_id, current_user.id)
    patch = DebuggerRepository.get_patch(db, patch_id)
    if not patch or patch.project_id != project_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Patch not found.")
    meta = patch.patch_metadata or {}
    return PatchItem(
        id=patch.id,
        issue_id=patch.issue_id,
        project_id=patch.project_id,
        file_path=patch.file_path,
        original_hash=patch.original_hash or "",
        original_content=patch.original_content or "",
        proposed_content=patch.proposed_content or "",
        start_line=patch.start_line or 1,
        end_line=patch.end_line or 1,
        explanation=meta.get("explanation", ""),
        side_effects=meta.get("side_effects"),
        suggested_tests=meta.get("suggested_tests", []),
        validation_status=patch.validation_status,
        approval_status=patch.approval_status,
    )


@router.post("/fixes/{patch_id}/validate", response_model=ValidatePatchResponse)
def validate_fix(
    project_id: str = Path(..., description="UUID of the project"),
    patch_id: str = Path(..., description="UUID of the patch"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Validates patch security boundaries and syntax integrity before application."""
    return DebuggerService.validate_patch(
        db=db,
        project_id=project_id,
        user_id=current_user.id,
        patch_id=patch_id,
    )


@router.post("/fixes/{patch_id}/approve", response_model=ApplyPatchResponse)
def approve_and_apply_fix(
    project_id: str = Path(..., description="UUID of the project"),
    patch_id: str = Path(..., description="UUID of the patch"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """User approves patch: atomically updates target file and creates backup."""
    return DebuggerService.apply_patch(
        db=db,
        project_id=project_id,
        user_id=current_user.id,
        req=ApplyPatchRequest(patch_id=patch_id, approved=True),
    )


@router.post("/fixes/{patch_id}/reject")
def reject_fix(
    project_id: str = Path(..., description="UUID of the project"),
    patch_id: str = Path(..., description="UUID of the patch"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """User rejects proposed patch without modifying code."""
    DebuggerService.verify_project_access(db, project_id, current_user.id)
    DebuggerRepository.update_patch_status(db, patch_id, "REJECTED")
    return {"status": "REJECTED", "patch_id": patch_id}


@router.post("/fixes/{patch_id}/rollback", response_model=RollbackResponse)
def rollback_fix(
    project_id: str = Path(..., description="UUID of the project"),
    patch_id: str = Path(..., description="UUID of the patch"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Atomically rolls back an applied patch from its timestamped backup."""
    return DebuggerService.rollback_patch(
        db=db,
        project_id=project_id,
        user_id=current_user.id,
        req=RollbackRequest(patch_id=patch_id, confirmed=True),
    )


@router.post("/tests/preview", response_model=TestPreviewResponse)
def preview_tests(
    project_id: str = Path(..., description="UUID of the project"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Discovers available test suites in the repository."""
    return DebuggerService.preview_tests(db=db, project_id=project_id, user_id=current_user.id)


@router.post("/tests/execute", response_model=TestExecuteResponse)
def execute_test(
    project_id: str = Path(..., description="UUID of the project"),
    req: TestExecuteRequest = ...,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Executes an approved regression test command with a sandboxed timeout."""
    return DebuggerService.execute_test(
        db=db, project_id=project_id, user_id=current_user.id, req=req
    )


@router.get("/history")
def get_debugger_history(
    project_id: str = Path(..., description="UUID of the project"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Retrieves debugging sessions and modifications audit history."""
    DebuggerService.verify_project_access(db, project_id, current_user.id)
    sessions = DebuggerRepository.list_sessions(db, project_id)
    modifications = DebuggerRepository.get_modifications_for_project(db, project_id)
    return {
        "sessions": [
            {
                "id": s.id,
                "title": s.session_title,
                "status": s.status,
                "summary": s.summary_json,
                "created_at": s.created_at.isoformat(),
            }
            for s in sessions
        ],
        "modifications": [
            {
                "id": m.id,
                "patch_id": m.patch_id,
                "file_path": m.file_path,
                "original_hash": m.original_hash,
                "updated_hash": m.updated_hash,
                "status": m.modification_status,
                "created_at": m.created_at.isoformat(),
            }
            for m in modifications
        ],
    }
