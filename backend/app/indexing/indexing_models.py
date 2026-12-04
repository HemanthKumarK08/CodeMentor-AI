import hashlib
from dataclasses import dataclass
from typing import Optional, Dict, Any


@dataclass
class SemanticChunk:
    """Represents a coherent, semantically bounded slice of code ready for embedding."""
    chunk_id: str
    project_id: str
    file_path: str
    language: str
    start_line: int
    end_line: int
    content: str
    chunk_hash: str
    source_hash: str
    chunking_strategy: str  # ast_symbol, ast_split, line_fallback
    embedding_model: str
    symbol_name: Optional[str] = None
    symbol_type: Optional[str] = None
    parent_symbol: Optional[str] = None
    file_id: Optional[int] = None
    symbol_id: Optional[str] = None

    @classmethod
    def create(
        cls,
        project_id: str,
        file_path: str,
        language: str,
        start_line: int,
        end_line: int,
        content: str,
        source_hash: str,
        chunking_strategy: str,
        embedding_model: str,
        symbol_name: Optional[str] = None,
        symbol_type: Optional[str] = None,
        parent_symbol: Optional[str] = None,
        file_id: Optional[int] = None,
        symbol_id: Optional[str] = None,
    ) -> "SemanticChunk":
        clean_content = content.strip()
        chunk_hash = hashlib.sha256(clean_content.encode("utf-8")).hexdigest()
        
        # Deterministic chunk ID derived from project, path, lines, and content hash
        id_material = f"{project_id}:{file_path}:{start_line}:{end_line}:{chunk_hash[:16]}"
        chunk_id = hashlib.sha256(id_material.encode("utf-8")).hexdigest()

        return cls(
            chunk_id=chunk_id,
            project_id=project_id,
            file_path=file_path,
            language=language,
            start_line=start_line,
            end_line=end_line,
            content=clean_content,
            chunk_hash=chunk_hash,
            source_hash=source_hash,
            chunking_strategy=chunking_strategy,
            embedding_model=embedding_model,
            symbol_name=symbol_name,
            symbol_type=symbol_type,
            parent_symbol=parent_symbol,
            file_id=file_id,
            symbol_id=symbol_id,
        )

    def to_metadata(self) -> Dict[str, Any]:
        """Returns ChromaDB-compliant primitive metadata dictionary."""
        return {
            "project_id": str(self.project_id),
            "file_path": str(self.file_path),
            "language": str(self.language),
            "start_line": int(self.start_line),
            "end_line": int(self.end_line),
            "symbol_name": str(self.symbol_name or ""),
            "symbol_type": str(self.symbol_type or ""),
            "parent_symbol": str(self.parent_symbol or ""),
            "chunk_hash": str(self.chunk_hash),
            "source_hash": str(self.source_hash),
            "chunking_strategy": str(self.chunking_strategy),
            "embedding_model": str(self.embedding_model),
            "file_id": int(self.file_id or 0),
        }
