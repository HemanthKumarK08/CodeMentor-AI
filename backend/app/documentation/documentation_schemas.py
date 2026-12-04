from typing import List, Optional, Dict, Any, Literal
from pydantic import BaseModel, Field


class DocOptions(BaseModel):
    target_audience: str = "Senior developer"  # Beginner, Intermediate, Senior developer, Technical reviewer, Project evaluator
    detail_level: str = "comprehensive"  # summary, standard, comprehensive
    include_diagrams: bool = True
    include_code_examples: bool = True


class GenerateDocRequest(BaseModel):
    doc_type: Literal["README", "API", "ARCHITECTURE", "CODE", "DATABASE", "TDD"] = "README"
    target_file: Optional[str] = None
    target_symbol: Optional[str] = None
    options: DocOptions = Field(default_factory=DocOptions)


class CitationItem(BaseModel):
    file_path: str
    start_line: int
    end_line: int
    symbol_name: Optional[str] = None


class DocDetailResponse(BaseModel):
    id: str
    project_id: str
    doc_type: str
    title: str
    content_markdown: str
    version: int
    confidence_score: float = 0.95
    citations: List[CitationItem] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)
    created_at: str
    updated_at: str


class DocSummaryResponse(BaseModel):
    id: str
    project_id: str
    doc_type: str
    title: str
    version: int
    created_at: str
    updated_at: str


class DocVersionResponse(BaseModel):
    id: str
    version: int
    doc_type: str
    title: str
    created_at: str


class DocExportResponse(BaseModel):
    document_id: str
    format: str  # markdown, html
    filename: str
    content: str
    mime_type: str
