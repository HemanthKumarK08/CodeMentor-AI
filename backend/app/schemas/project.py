from __future__ import annotations
from datetime import datetime
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field, ConfigDict


class ProjectCreateGitHub(BaseModel):
    repo_url: str = Field(..., description="Public HTTPS GitHub repository URL")
    name: Optional[str] = Field(None, max_length=150, description="Optional custom project name")
    branch: Optional[str] = Field(None, max_length=100, description="Optional Git branch")
    description: Optional[str] = Field(None, description="Optional project description")


class ProjectResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    user_id: int
    name: str
    description: Optional[str] = None
    source_type: str
    repo_url: Optional[str] = None
    default_branch: Optional[str] = "main"
    commit_hash: Optional[str] = None
    total_files: int = 0
    total_lines: int = 0
    status: str
    status_stage: Optional[str] = None
    progress_percentage: int = 0
    error_message: Optional[str] = None
    is_indexed: bool = False
    indexed_at: Optional[datetime] = None
    embedding_model: Optional[str] = None
    total_symbols: int = 0
    total_chunks: int = 0
    created_at: datetime
    updated_at: datetime


class ProjectStatusResponse(BaseModel):
    project_id: str
    status: str
    stage: Optional[str] = None
    progress_percentage: int = 0
    total_files: int = 0
    total_lines: int = 0
    error: Optional[str] = None


class FileTreeNode(BaseModel):
    name: str
    path: str
    type: str  # "file" or "directory"
    language: Optional[str] = None
    size_bytes: Optional[int] = None
    line_count: Optional[int] = None
    children: Optional[List[FileTreeNode]] = None


class FileContentResponse(BaseModel):
    file_path: str
    file_name: str
    language: str
    size_bytes: int
    total_lines: int
    content: str
    is_binary: bool = False
