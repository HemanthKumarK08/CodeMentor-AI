from sqlalchemy import Column, BigInteger, String, Integer, Boolean, DateTime, Text, JSON, ForeignKey, UniqueConstraint, func
from sqlalchemy.orm import relationship
from app.database.session import Base


class RepositoryFile(Base):
    __tablename__ = "repository_files"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    project_id = Column(String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    file_path = Column(String(500), nullable=False)
    file_name = Column(String(255), nullable=False)
    file_extension = Column(String(50), nullable=False)
    language = Column(String(50), nullable=False, index=True)
    file_size_bytes = Column(BigInteger, default=0, nullable=False)
    line_count = Column(Integer, default=0, nullable=False)
    sha256_hash = Column(String(64), nullable=False)
    is_indexed = Column(Boolean, default=False, nullable=False)
    ast_metadata = Column(JSON, nullable=True)

    # Phase 3 Indexing Fields
    parse_status = Column(String(32), default="UNPARSED", nullable=False)  # UNPARSED, PARSED, FAILED, UNSUPPORTED
    index_status = Column(String(32), default="UNINDEXED", nullable=False)  # UNINDEXED, INDEXED, SKIPPED, FAILED
    last_indexed_hash = Column(String(64), nullable=True)
    symbol_count = Column(Integer, default=0, nullable=False)
    chunk_count = Column(Integer, default=0, nullable=False)
    parse_error = Column(Text, nullable=True)

    created_at = Column(DateTime, server_default=func.now(), nullable=False)

    # Relationships
    project = relationship("Project", back_populates="files")
    symbols = relationship("RepositorySymbol", back_populates="file", cascade="all, delete-orphan")
    chunks = relationship("CodeChunk", back_populates="file", cascade="all, delete-orphan")

    __table_args__ = (
        UniqueConstraint("project_id", "file_path", name="uq_project_file"),
    )

    def __repr__(self) -> str:
        return f"<RepositoryFile(id={self.id}, path='{self.file_path}', language='{self.language}', parse='{self.parse_status}')>"
