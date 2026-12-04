from fastapi import APIRouter
from app.api.v1.endpoints import (
    auth,
    users,
    projects,
    indexing,
    chat,
    architecture,
    debugger,
    documentation,
    test_generation,
    health,
)

api_router = APIRouter()

# Include feature endpoint routers
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(users.router)
api_router.include_router(projects.router)
api_router.include_router(indexing.router)
api_router.include_router(chat.router)
api_router.include_router(architecture.router)
api_router.include_router(debugger.router)
api_router.include_router(documentation.router)
api_router.include_router(test_generation.router)
