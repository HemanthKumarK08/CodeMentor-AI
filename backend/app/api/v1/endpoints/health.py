import os
import time
import resource
from datetime import datetime
from typing import Dict, Any
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.logging import logger
from app.database.session import get_db, engine
from app.api.deps import get_current_user
from app.models.user import User

router = APIRouter(prefix="/health", tags=["Health & Observability"])

_START_TIME = time.time()


@router.get("", summary="Legacy Health Status")
def legacy_health():
    """Returns general health status for backwards compatibility."""
    return {
        "status": "healthy",
        "service": settings.PROJECT_NAME,
        "version": settings.VERSION,
        "environment": settings.ENVIRONMENT,
        "ai_model": settings.GEMINI_MODEL,
        "fallback_model": settings.GEMINI_FALLBACK_MODEL,
    }


@router.get("/live", summary="Kubernetes / Container Liveness Probe")
def liveness_probe():
    """
    Lightweight probe to verify the application process is running and event loop is responsive.
    Returns 200 OK immediately.
    """
    uptime = time.time() - _START_TIME
    return {
        "status": "alive",
        "service": settings.PROJECT_NAME,
        "uptime_seconds": round(uptime, 2),
        "timestamp": datetime.utcnow().isoformat() + "Z",
    }


@router.get("/ready", summary="Service Readiness Probe")
def readiness_probe(db: Session = Depends(get_db)):
    """
    Readiness probe to verify external dependencies:
    1. MySQL database connection via SELECT 1.
    2. Vector database directory existence and writeability.
    Returns 200 OK if ready, 503 Service Unavailable if unhealthy.
    """
    checks: Dict[str, Any] = {}
    is_ready = True

    # 1. Check MySQL
    try:
        db.execute(text("SELECT 1")).scalar()
        checks["database"] = {
            "status": "connected",
            "type": "mysql",
        }
    except Exception as e:
        logger.error(f"Readiness probe MySQL failure: {e}")
        checks["database"] = {
            "status": "disconnected",
            "error": str(e),
        }
        is_ready = False

    # 2. Check Vector Storage & Vault Directories
    vault_dir = settings.STORAGE_PROJECTS_DIR
    chroma_dir = settings.CHROMA_PERSIST_DIR
    try:
        os.makedirs(vault_dir, exist_ok=True)
        os.makedirs(chroma_dir, exist_ok=True)
        checks["storage"] = {
            "vault_dir": os.path.isdir(vault_dir) and os.access(vault_dir, os.W_OK),
            "chroma_dir": os.path.isdir(chroma_dir) and os.access(chroma_dir, os.W_OK),
        }
    except Exception as e:
        logger.error(f"Readiness probe storage failure: {e}")
        checks["storage"] = {
            "error": str(e),
        }
        is_ready = False

    status_code = status.HTTP_200_OK if is_ready else status.HTTP_503_SERVICE_UNAVAILABLE
    return JSONResponse(
        status_code=status_code,
        content={
            "status": "ready" if is_ready else "unready",
            "checks": checks,
            "timestamp": datetime.utcnow().isoformat() + "Z",
        },
    )


@router.get("/diagnostics", summary="Operational System Diagnostics (Authenticated)")
def diagnostics_probe(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Detailed diagnostic status for authorized administrators and monitoring agents.
    Requires Bearer token authentication to prevent operational reconnaissance.
    Provides memory, connection pool metrics, storage stats, and AI model config
    without disclosing host paths, credentials, or API keys.
    """
    uptime = time.time() - _START_TIME

    # Database pool metrics
    pool = engine.pool
    pool_metrics = {
        "size": pool.size(),
        "checkedin": pool.checkedin(),
        "checkedout": pool.checkedout(),
        "overflow": pool.overflow(),
    }

    # Memory usage via getrusage
    usage = resource.getrusage(resource.RUSAGE_SELF)
    max_rss_mb = round(usage.ru_maxrss / (1024 * 1024) if "darwin" in os.sys.platform else usage.ru_maxrss / 1024, 2)

    # Disk usage of vault
    vault_stat = os.statvfs(settings.STORAGE_PROJECTS_DIR) if os.path.exists(settings.STORAGE_PROJECTS_DIR) else None
    disk_metrics = {}
    if vault_stat:
        free_gb = round((vault_stat.f_bavail * vault_stat.f_frsize) / (1024 ** 3), 2)
        total_gb = round((vault_stat.f_blocks * vault_stat.f_frsize) / (1024 ** 3), 2)
        disk_metrics = {"total_gb": total_gb, "free_gb": free_gb}

    return {
        "service": settings.PROJECT_NAME,
        "version": settings.VERSION,
        "environment": settings.ENVIRONMENT,
        "uptime_seconds": round(uptime, 2),
        "timestamp": datetime.utcnow().isoformat() + "Z",
        "database_pool": pool_metrics,
        "memory": {
            "max_rss_mb": max_rss_mb,
        },
        "disk": disk_metrics,
        "ai_models": {
            "chat_model": settings.GEMINI_MODEL,
            "fallback_model": settings.GEMINI_FALLBACK_MODEL,
            "embedding_model": settings.EMBEDDING_MODEL_NAME,
            "embedding_dim": settings.EMBEDDING_DIMENSION,
        },
    }
