import uuid
from datetime import datetime
from sqlalchemy import Column, BigInteger, String, Integer, DateTime, ForeignKey, Index
from sqlalchemy.orm import relationship
from app.database.base import Base

class CodeChunk(Base):
    __tablename__ = "code_chunks"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    project_id = Column(String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    repository_file_id = Column(BigInteger, ForeignKey("repository_files.id", ondelete="CASCADE"), nullable=False, index=True)
    symbol_id = Column(String(36), ForeignKey("repository_symbols.id", ondelete="SET NULL"), nullable=True, index=True)
    chunk_identifier = Column(String(255), nullable=False, index=True)  # Deterministic ChromaDB vector ID
    chunk_hash = Column(String(64), nullable=False)
    source_hash = Column(String(64), nullable=False)
    start_line = Column(Integer, nullable=False)
    end_line = Column(Integer, nullable=False)
    chunking_strategy = Column(String(64), nullable=False)  # ast_symbol, ast_split, line_fallback
    embedding_model = Column(String(128), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    # Relationships
    project = relationship("Project", back_populates="chunks")
    file = relationship("RepositoryFile", back_populates="chunks")
    symbol = relationship("RepositorySymbol", back_populates="chunks")

    __table_args__ = (
        Index("ix_chunks_project_file", "project_id", "repository_file_id"),
        Index("ix_chunks_identifier", "chunk_identifier", unique=True),
    )
