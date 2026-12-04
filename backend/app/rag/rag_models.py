from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field


class RetrievedChunk(BaseModel):
    """Represents a validated source code chunk retrieved for LLM context."""
    context_id: int  # 1-based index: [Source 1], [Source 2]
    chunk_id: str
    file_path: str
    start_line: int
    end_line: int
    language: str
    primary_symbol: Optional[str] = None
    symbol_type: Optional[str] = None
    source_content: str
    similarity_score: float = 0.0  # 0.0 to 1.0
    retrieval_method: str = "semantic"  # "semantic" | "symbol_exact" | "file_path"


class SourceCitation(BaseModel):
    """Verified, clickable source reference returned with AI answers."""
    citation_id: int
    file_path: str
    start_line: int
    end_line: int
    symbol_name: Optional[str] = None
    symbol_type: Optional[str] = None
    language: str = "plaintext"
    code_preview: str = ""


class ContextPackage(BaseModel):
    """Structured context payload assembled for Gemini prompt."""
    project_id: str
    project_name: str
    question: str
    sources: List[RetrievedChunk] = []
    formatted_context_str: str = ""
    has_sufficient_evidence: bool = True
    total_chars: int = 0
    estimated_tokens: int = 0


class RAGResponse(BaseModel):
    """Final grounded answer with citations and retrieval telemetry."""
    answer: str
    citations: List[SourceCitation] = []
    sources_used: List[RetrievedChunk] = []
    model: str = ""
    prompt_tokens: int = 0
    completion_tokens: int = 0
    has_sufficient_evidence: bool = True
