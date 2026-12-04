import uuid
from sqlalchemy import Column, String, Text, BigInteger, Integer, Boolean, DateTime, Enum, ForeignKey, func
from sqlalchemy.orm import relationship
from app.database.session import Base


class Project(Base):
    __tablename__ = "projects"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(BigInteger, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    name = Column(String(150), nullable=False)
    description = Column(Text, nullable=True)
    source_type = Column(Enum("ZIP", "GITHUB", name="source_type_enum"), nullable=False)
    repo_url = Column(String(512), nullable=True)
    local_path = Column(String(512), nullable=False)
    default_branch = Column(String(100), default="main", nullable=True)
    commit_hash = Column(String(64), nullable=True)
    total_files = Column(Integer, default=0, nullable=False)
    total_lines = Column(BigInteger, default=0, nullable=False)
    status = Column(
        Enum("PENDING", "CLONING", "EXTRACTING", "SCANNING", "INDEXING", "READY", "FAILED", name="project_status_enum"),
        default="PENDING",
        nullable=False,
        index=True,
    )
    status_stage = Column(String(255), nullable=True)
    progress_percentage = Column(Integer, default=0, nullable=False)
    error_message = Column(Text, nullable=True)

    # Phase 3 Indexing Fields
    is_indexed = Column(Boolean, default=False, nullable=False)
    indexed_at = Column(DateTime, nullable=True)
    embedding_model = Column(String(128), nullable=True)
    total_symbols = Column(Integer, default=0, nullable=False)
    total_chunks = Column(Integer, default=0, nullable=False)

    created_at = Column(DateTime, server_default=func.now(), nullable=False)
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now(), nullable=False)

    # Relationships
    owner = relationship("User", back_populates="projects")
    files = relationship("RepositoryFile", back_populates="project", cascade="all, delete-orphan")
    symbols = relationship("RepositorySymbol", back_populates="project", cascade="all, delete-orphan")
    chunks = relationship("CodeChunk", back_populates="project", cascade="all, delete-orphan")
    indexing_jobs = relationship("IndexingJob", back_populates="project", cascade="all, delete-orphan")
    conversations = relationship("Conversation", back_populates="project", cascade="all, delete-orphan")
    reports = relationship("AnalysisReport", back_populates="project", cascade="all, delete-orphan")
    architecture_analyses = relationship("ArchitectureAnalysis", back_populates="project", cascade="all, delete-orphan")
    debugging_sessions = relationship("DebuggingSession", back_populates="project", cascade="all, delete-orphan")
    generated_documents = relationship("GeneratedDocument", back_populates="project", cascade="all, delete-orphan")
    generated_test_suites = relationship("GeneratedTestSuite", back_populates="project", cascade="all, delete-orphan")

    def __repr__(self) -> str:
        return f"<Project(id='{self.id}', name='{self.name}', status='{self.status}', is_indexed={self.is_indexed})>"
