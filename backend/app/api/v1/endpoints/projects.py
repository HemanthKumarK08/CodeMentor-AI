import os
import tempfile
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, BackgroundTasks, status, Query
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.database.session import get_db, SessionLocal
from app.models.user import User
from app.api.deps import get_current_user
from app.services.project_service import ProjectService
from app.schemas.project import (
    ProjectCreateGitHub,
    ProjectResponse,
    ProjectStatusResponse,
    FileTreeNode,
    FileContentResponse,
)
from app.security.limits import (
    MAX_ZIP_UPLOAD_BYTES,
    IngestionError,
    ZipSlipError,
    ZipBombError,
    FileLimitExceededError,
    InvalidRepositoryUrlError,
    GitCloneError,
    ProjectAccessDeniedError,
    FileNotFoundInProjectError,
)
from app.repository.github_handler import validate_github_url

router = APIRouter(prefix="/projects", tags=["Projects & Repository Ingestion"])


def _get_worker_db() -> Session:
    """Returns a DB session for background tasks, honoring test dependency overrides if set."""
    from main import app
    if get_db in app.dependency_overrides:
        gen = app.dependency_overrides[get_db]()
        return next(gen)
    return SessionLocal()


def _background_zip_worker(project_id: str, user_id: int, temp_zip_path: str):
    """Background worker that opens staging temp file, executes ingestion, and cleans up."""
    db: Session = _get_worker_db()
    try:
        with open(temp_zip_path, "rb") as fp:
            ProjectService.process_zip_import(db, project_id, user_id, fp)
    finally:
        # Only close if not a shared test session
        from main import app
        if get_db not in app.dependency_overrides:
            db.close()
        if os.path.exists(temp_zip_path):
            try:
                os.remove(temp_zip_path)
            except OSError:
                pass


def _background_github_worker(project_id: str, user_id: int, repo_url: str, branch: Optional[str] = None):
    """Background worker that clones and ingests a public GitHub repository."""
    db: Session = _get_worker_db()
    try:
        ProjectService.process_github_import(db, project_id, user_id, repo_url, branch=branch)
    finally:
        from main import app
        if get_db not in app.dependency_overrides:
            db.close()


@router.post(
    "/import/zip",
    response_model=ProjectResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Upload and ingest a repository from a ZIP archive",
)
async def import_zip(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    name: Optional[str] = Form(None),
    description: Optional[str] = Form(None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Accepts a compressed ZIP archive (max 50 MB), creates a pending project,
    and dispatches background extraction, security validation, and file scanning.
    """
    filename = file.filename or "uploaded_repository.zip"
    if not filename.lower().endswith(".zip"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid file format. Only .zip archives are supported.",
        )

    # Save to staging file while enforcing upload limit
    temp_fd, temp_zip_path = tempfile.mkstemp(prefix="codementor_upload_", suffix=".zip")
    total_bytes = 0

    try:
        with os.fdopen(temp_fd, "wb") as out_f:
            while True:
                chunk = await file.read(65536)
                if not chunk:
                    break
                total_bytes += len(chunk)
                if total_bytes > MAX_ZIP_UPLOAD_BYTES:
                    raise HTTPException(
                        status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                        detail=f"Archive size exceeds maximum allowed upload limit of {MAX_ZIP_UPLOAD_BYTES // (1024*1024)} MB.",
                    )
                out_f.write(chunk)
    except Exception:
        if os.path.exists(temp_zip_path):
            os.remove(temp_zip_path)
        raise

    project_name = name.strip() if name and name.strip() else os.path.splitext(filename)[0]

    project = ProjectService.create_project_record(
        db=db,
        user_id=current_user.id,
        name=project_name,
        source_type="ZIP",
        description=description,
    )

    # Dispatch to background task
    background_tasks.add_task(_background_zip_worker, project.id, current_user.id, temp_zip_path)

    return ProjectResponse.model_validate(project)


@router.post(
    "/import/github",
    response_model=ProjectResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Import a repository from a public GitHub repository URL",
)
def import_github(
    payload: ProjectCreateGitHub,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Validates a public GitHub URL, creates a pending project, and dispatches
    a shallow Git clone, security scan, and file cataloging in the background.
    """
    try:
        url_info = validate_github_url(payload.repo_url)
    except InvalidRepositoryUrlError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

    project_name = payload.name.strip() if payload.name and payload.name.strip() else url_info["project_name"]

    project = ProjectService.create_project_record(
        db=db,
        user_id=current_user.id,
        name=project_name,
        source_type="GITHUB",
        repo_url=url_info["clean_url"],
        default_branch=payload.branch or "main",
        description=payload.description,
    )

    background_tasks.add_task(
        _background_github_worker,
        project.id,
        current_user.id,
        url_info["clean_url"],
        payload.branch,
    )

    return ProjectResponse.model_validate(project)


@router.get(
    "",
    response_model=List[ProjectResponse],
    summary="List all imported projects for the authenticated developer",
)
def list_projects(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    projects = ProjectService.list_user_projects(db, current_user.id)
    return [ProjectResponse.model_validate(p) for p in projects]


@router.get(
    "/{project_id}",
    response_model=ProjectResponse,
    summary="Get project details by UUID",
)
def get_project(
    project_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        project = ProjectService.get_project_by_id(db, project_id, current_user.id)
        return ProjectResponse.model_validate(project)
    except ProjectAccessDeniedError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Project '{project_id}' was not found or access is denied.",
        )


@router.get(
    "/{project_id}/status",
    response_model=ProjectStatusResponse,
    summary="Get real-time ingestion status and progress",
)
def get_project_status(
    project_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        project = ProjectService.get_project_by_id(db, project_id, current_user.id)
        return ProjectStatusResponse(
            project_id=project.id,
            status=project.status,
            stage=project.status_stage,
            progress_percentage=project.progress_percentage,
            total_files=project.total_files,
            total_lines=project.total_lines,
            error=project.error_message,
        )
    except ProjectAccessDeniedError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Project '{project_id}' was not found or access is denied.",
        )


@router.get(
    "/{project_id}/files/tree",
    summary="Get hierarchical file tree of the project",
)
def get_file_tree(
    project_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        tree = ProjectService.get_file_tree(db, project_id, current_user.id)
        return tree
    except ProjectAccessDeniedError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Project '{project_id}' was not found or access is denied.",
        )


@router.get(
    "/{project_id}/files/content",
    response_model=FileContentResponse,
    summary="Retrieve raw source file content for Monaco Editor display",
)
def get_file_content(
    project_id: str,
    path: Optional[str] = Query(None, description="Relative file path within repository"),
    file_path: Optional[str] = Query(None, description="Alternative alias for relative file path"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if path is not None and file_path is not None and path != file_path:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Conflicting parameters: 'path' and 'file_path' cannot have different values.",
        )
    target_path = path if path is not None else file_path
    if not target_path or not target_path.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Missing required parameter: 'path' or 'file_path' must be provided.",
        )

    try:
        content_info = ProjectService.read_file_content(db, project_id, current_user.id, target_path.strip())
        return FileContentResponse(**content_info)
    except ProjectAccessDeniedError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Project '{project_id}' was not found or access is denied.",
        )
    except (FileNotFoundInProjectError, IngestionError, ZipSlipError) as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@router.get(
    "/{project_id}/files/raw",
    summary="Stream authenticated raw repository image asset (PNG, JPEG, GIF, WebP)",
)
def get_raw_file(
    project_id: str,
    path: Optional[str] = Query(None, description="Relative file path within repository"),
    file_path: Optional[str] = Query(None, description="Alternative alias for relative file path"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if path is not None and file_path is not None and path != file_path:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Conflicting parameters: 'path' and 'file_path' cannot have different values.",
        )
    target_path = path if path is not None else file_path
    if not target_path or not target_path.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Missing required parameter: 'path' or 'file_path' must be provided.",
        )

    try:
        abs_path, mime_type, file_size = ProjectService.get_raw_image_file(
            db, project_id, current_user.id, target_path.strip()
        )
        return FileResponse(
            path=abs_path,
            media_type=mime_type,
            headers={
                "X-Content-Type-Options": "nosniff",
                "Cache-Control": "private, max-age=3600",
            },
        )
    except ProjectAccessDeniedError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Project '{project_id}' was not found or access is denied.",
        )
    except (FileNotFoundInProjectError, IngestionError, ZipSlipError) as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@router.delete(
    "/{project_id}",
    summary="Delete a project, its files on disk, and all database records",
)
def delete_project(
    project_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        ProjectService.delete_project(db, project_id, current_user.id)
        return {"success": True, "message": f"Project '{project_id}' successfully deleted."}
    except ProjectAccessDeniedError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Project '{project_id}' was not found or access is denied.",
        )
