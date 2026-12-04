from datetime import datetime
from typing import List, Optional, Dict
from pydantic import BaseModel, ConfigDict


class IndexingJobResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    project_id: str
    status: str
    progress_percentage: int
    current_stage: Optional[str] = None
    total_files: int
    processed_files: int
    skipped_files: int
    failed_files: int
    total_symbols: int
    total_chunks: int
    error_message: Optional[str] = None
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    created_at: datetime


class IndexingStatsResponse(BaseModel):
    project_id: str
    is_indexed: bool
    indexed_at: Optional[datetime] = None
    embedding_model: Optional[str] = None
    total_files: int
    total_symbols: int
    total_chunks: int
    vector_count: int
    languages_summary: Dict[str, int] = {}


class SymbolResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    project_id: str
    repository_file_id: int
    file_path: Optional[str] = None
    symbol_name: str
    symbol_type: str
    language: str
    parent_symbol: Optional[str] = None
    start_line: int
    end_line: int
    symbol_hash: str
    created_at: datetime


class SymbolDetailResponse(SymbolResponse):
    source_snippet: Optional[str] = None


class SymbolListResponse(BaseModel):
    total: int
    page: int
    limit: int
    pages: int
    symbols: List[SymbolResponse]
