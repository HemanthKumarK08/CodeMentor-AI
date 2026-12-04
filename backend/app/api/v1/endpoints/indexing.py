import os
import math
from typing import Optional, List
from fastapi import APIRouter, Depends, HTTPException, status, Query, BackgroundTasks
from sqlalchemy.orm import Session
from sqlalchemy import func

from app.api.deps import get_current_user
from app.core.config import settings
from app.database.session import get_db, SessionLocal
from app.models.user import User
from app.models.project import Project
from app.models.repository_file import RepositoryFile
from app.models.repository_symbol import RepositorySymbol
from app.models.code_chunk import CodeChunk
from app.models.indexing_job import IndexingJob
from app.indexing.indexing_service import IndexingService
from app.indexing.chroma_service import ChromaService
from app.security.path_guard import safe_join
from app.schemas.indexing import (
    IndexingJobResponse,
    IndexingStatsResponse,
    SymbolResponse,
    SymbolDetailResponse,
    SymbolListResponse,
)

router = APIRouter()


def _get_worker_db() -> Session:
    from main import app
    if get_db in app.dependency_overrides:
        gen = app.dependency_overrides[get_db]()
        return next(gen)
    return SessionLocal()


def _run_indexing_in_background(project_id: str, user_id: int, job_id: str, is_rebuild: bool = False):
    from main import app
    is_test = get_db in app.dependency_overrides
    worker_db = _get_worker_db()
    try:
        if is_rebuild:
            from app.services.project_service import ProjectService
            try:
                ProjectService.rescan_project_files(worker_db, project_id, user_id)
            except Exception as rescan_err:
                logger.warning(f"Rescan prior to rebuild encountered issue for {project_id}: {rescan_err}")

        service = IndexingService(db=worker_db)
        service.run_indexing_pipeline(
            project_id=project_id,
            user_id=user_id,
            job_id=job_id,
            is_rebuild=is_rebuild,
        )
    finally:
        if not is_test:
            worker_db.close()


@router.post(
    "/projects/{project_id}/index",
    response_model=IndexingJobResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Start repository indexing or incremental re-indexing",
)
def start_indexing(
    project_id: str,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    project = db.query(Project).filter(
        Project.id == project_id,
        Project.user_id == current_user.id,
    ).first()

    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found or access denied.",
        )

    service = IndexingService(db=db)
    job = service.create_indexing_job(project=project, user_id=current_user.id)

    background_tasks.add_task(
        _run_indexing_in_background,
        project_id=project.id,
        user_id=current_user.id,
        job_id=job.id,
        is_rebuild=False,
    )

    return job


@router.post(
    "/projects/{project_id}/index/rebuild",
    response_model=IndexingJobResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Controlled full rebuild of repository index",
)
def rebuild_indexing(
    project_id: str,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    project = db.query(Project).filter(
        Project.id == project_id,
        Project.user_id == current_user.id,
    ).first()

    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found or access denied.",
        )

    service = IndexingService(db=db)
    job = service.create_indexing_job(project=project, user_id=current_user.id)

    background_tasks.add_task(
        _run_indexing_in_background,
        project_id=project.id,
        user_id=current_user.id,
        job_id=job.id,
        is_rebuild=True,
    )

    return job


@router.get(
    "/projects/{project_id}/index/status",
    response_model=IndexingJobResponse,
    summary="Get current or most recent indexing job status",
)
def get_indexing_status(
    project_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    project = db.query(Project).filter(
        Project.id == project_id,
        Project.user_id == current_user.id,
    ).first()

    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found or access denied.",
        )

    latest_job = db.query(IndexingJob).filter(
        IndexingJob.project_id == project_id
    ).order_by(IndexingJob.created_at.desc()).first()

    if latest_job:
        return latest_job

    # Synthesize from project record if no job history exists yet
    return IndexingJobResponse(
        id="initial",
        project_id=project.id,
        status="COMPLETED" if project.is_indexed else "PENDING",
        progress_percentage=100 if project.is_indexed else 0,
        current_stage="Not indexed yet" if not project.is_indexed else "Indexed",
        total_files=project.total_files,
        processed_files=project.total_files if project.is_indexed else 0,
        skipped_files=0,
        failed_files=0,
        total_symbols=project.total_symbols,
        total_chunks=project.total_chunks,
        created_at=project.created_at,
    )


@router.get(
    "/projects/{project_id}/index/stats",
    response_model=IndexingStatsResponse,
    summary="Get repository indexing statistics and vector counts",
)
def get_indexing_stats(
    project_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    project = db.query(Project).filter(
        Project.id == project_id,
        Project.user_id == current_user.id,
    ).first()

    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found or access denied.",
        )

    chroma = ChromaService()
    vector_count = chroma.count_vectors(project.id)

    # Calculate language distribution across files
    lang_counts = db.query(
        RepositoryFile.language, func.count(RepositoryFile.id)
    ).filter(
        RepositoryFile.project_id == project_id
    ).group_by(RepositoryFile.language).all()

    languages_summary = {lang: count for lang, count in lang_counts}

    return IndexingStatsResponse(
        project_id=project.id,
        is_indexed=project.is_indexed,
        indexed_at=project.indexed_at,
        embedding_model=project.embedding_model or settings.EMBEDDING_MODEL_NAME,
        total_files=project.total_files,
        total_symbols=project.total_symbols,
        total_chunks=project.total_chunks,
        vector_count=vector_count,
        languages_summary=languages_summary,
    )


@router.get(
    "/projects/{project_id}/symbols",
    response_model=SymbolListResponse,
    summary="List extracted AST symbols with search and filters",
)
def list_project_symbols(
    project_id: str,
    page: int = Query(1, ge=1),
    limit: int = Query(50, ge=1, le=200),
    file_id: Optional[int] = None,
    symbol_type: Optional[str] = None,
    language: Optional[str] = None,
    search: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    project = db.query(Project).filter(
        Project.id == project_id,
        Project.user_id == current_user.id,
    ).first()

    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found or access denied.",
        )

    query = db.query(
        RepositorySymbol,
        RepositoryFile.file_path,
    ).join(
        RepositoryFile,
        RepositorySymbol.repository_file_id == RepositoryFile.id,
    ).filter(
        RepositorySymbol.project_id == project_id
    )

    if file_id:
        query = query.filter(RepositorySymbol.repository_file_id == file_id)
    if symbol_type:
        query = query.filter(RepositorySymbol.symbol_type == symbol_type.lower())
    if language:
        query = query.filter(RepositorySymbol.language == language.lower())
    if search:
        query = query.filter(RepositorySymbol.symbol_name.ilike(f"%{search.strip()}%"))

    total = query.count()
    pages = max(1, math.ceil(total / limit))
    offset = (page - 1) * limit

    records = query.order_by(
        RepositoryFile.file_path.asc(),
        RepositorySymbol.start_line.asc(),
    ).offset(offset).limit(limit).all()

    symbols = []
    for sym, file_path in records:
        symbols.append(
            SymbolResponse(
                id=sym.id,
                project_id=sym.project_id,
                repository_file_id=sym.repository_file_id,
                file_path=file_path,
                symbol_name=sym.symbol_name,
                symbol_type=sym.symbol_type,
                language=sym.language,
                parent_symbol=sym.parent_symbol,
                start_line=sym.start_line,
                end_line=sym.end_line,
                symbol_hash=sym.symbol_hash,
                created_at=sym.created_at,
            )
        )

    return SymbolListResponse(
        total=total,
        page=page,
        limit=limit,
        pages=pages,
        symbols=symbols,
    )


@router.get(
    "/projects/{project_id}/symbols/{symbol_id}",
    response_model=SymbolDetailResponse,
    summary="Get symbol details and source code slice",
)
def get_symbol_detail(
    project_id: str,
    symbol_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    project = db.query(Project).filter(
        Project.id == project_id,
        Project.user_id == current_user.id,
    ).first()

    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found or access denied.",
        )

    record = db.query(
        RepositorySymbol,
        RepositoryFile.file_path,
    ).join(
        RepositoryFile,
        RepositorySymbol.repository_file_id == RepositoryFile.id,
    ).filter(
        RepositorySymbol.id == symbol_id,
        RepositorySymbol.project_id == project_id,
    ).first()

    if not record:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Symbol not found.",
        )

    sym, file_path = record
    source_snippet = None

    try:
        abs_path = safe_join(project.local_path, file_path)
        if os.path.isfile(abs_path):
            with open(abs_path, "r", encoding="utf-8", errors="replace") as f:
                lines = f.readlines()
            # Extract line range (1-based inclusive)
            snippet_lines = lines[sym.start_line - 1 : sym.end_line]
            source_snippet = "".join(snippet_lines)
    except Exception as e:
        logger.warning(f"Could not read source snippet for symbol {symbol_id}: {e}")

    return SymbolDetailResponse(
        id=sym.id,
        project_id=sym.project_id,
        repository_file_id=sym.repository_file_id,
        file_path=file_path,
        symbol_name=sym.symbol_name,
        symbol_type=sym.symbol_type,
        language=sym.language,
        parent_symbol=sym.parent_symbol,
        start_line=sym.start_line,
        end_line=sym.end_line,
        symbol_hash=sym.symbol_hash,
        created_at=sym.created_at,
        source_snippet=source_snippet,
    )


@router.get(
    "/projects/{project_id}/files/{file_id}/symbols",
    response_model=List[SymbolResponse],
    summary="Get all AST symbols extracted for a specific file",
)
def get_file_symbols(
    project_id: str,
    file_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    project = db.query(Project).filter(
        Project.id == project_id,
        Project.user_id == current_user.id,
    ).first()

    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found or access denied.",
        )

    file_record = db.query(RepositoryFile).filter(
        RepositoryFile.id == file_id,
        RepositoryFile.project_id == project_id,
    ).first()

    if not file_record:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="File record not found in project.",
        )

    symbols = db.query(RepositorySymbol).filter(
        RepositorySymbol.repository_file_id == file_id
    ).order_by(RepositorySymbol.start_line.asc()).all()

    return [
        SymbolResponse(
            id=s.id,
            project_id=s.project_id,
            repository_file_id=s.repository_file_id,
            file_path=file_record.file_path,
            symbol_name=s.symbol_name,
            symbol_type=s.symbol_type,
            language=s.language,
            parent_symbol=s.parent_symbol,
            start_line=s.start_line,
            end_line=s.end_line,
            symbol_hash=s.symbol_hash,
            created_at=s.created_at,
        )
        for s in symbols
    ]


@router.delete(
    "/projects/{project_id}/index",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete repository vector index and reset indexing metadata",
)
def delete_indexing(
    project_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    project = db.query(Project).filter(
        Project.id == project_id,
        Project.user_id == current_user.id,
    ).first()

    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found or access denied.",
        )

    service = IndexingService(db=db)
    service.delete_project_index(project_id)
    return None
