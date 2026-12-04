import uuid
from datetime import datetime
from sqlalchemy import Column, BigInteger, String, Integer, DateTime, ForeignKey, Index
from sqlalchemy.orm import relationship
from app.database.base import Base

class RepositorySymbol(Base):
    __tablename__ = "repository_symbols"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    project_id = Column(String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    repository_file_id = Column(BigInteger, ForeignKey("repository_files.id", ondelete="CASCADE"), nullable=False, index=True)
    symbol_name = Column(String(255), nullable=False, index=True)
    symbol_type = Column(String(64), nullable=False, index=True)  # function, class, method, interface, sql_table, etc.
    language = Column(String(32), nullable=False, index=True)
    parent_symbol = Column(String(255), nullable=True)
    start_line = Column(Integer, nullable=False)
    end_line = Column(Integer, nullable=False)
    symbol_hash = Column(String(64), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    # Relationships
    project = relationship("Project", back_populates="symbols")
    file = relationship("RepositoryFile", back_populates="symbols")
    chunks = relationship("CodeChunk", back_populates="symbol", cascade="all, delete-orphan")

    __table_args__ = (
        Index("ix_symbols_project_type", "project_id", "symbol_type"),
        Index("ix_symbols_file_lines", "repository_file_id", "start_line"),
    )
