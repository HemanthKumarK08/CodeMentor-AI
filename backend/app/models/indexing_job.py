import uuid
from datetime import datetime
from sqlalchemy import Column, String, BigInteger, Integer, DateTime, ForeignKey, Text, Index
from sqlalchemy.orm import relationship
from app.database.base import Base

class IndexingJob(Base):
    __tablename__ = "indexing_jobs"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    project_id = Column(String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(BigInteger, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    status = Column(String(32), default="PENDING", nullable=False)  # PENDING, PARSING, CHUNKING, EMBEDDING, COMPLETED, FAILED
    progress_percentage = Column(Integer, default=0, nullable=False)
    current_stage = Column(String(255), nullable=True)
    total_files = Column(Integer, default=0, nullable=False)
    processed_files = Column(Integer, default=0, nullable=False)
    skipped_files = Column(Integer, default=0, nullable=False)
    failed_files = Column(Integer, default=0, nullable=False)
    total_symbols = Column(Integer, default=0, nullable=False)
    total_chunks = Column(Integer, default=0, nullable=False)
    error_message = Column(Text, nullable=True)
    started_at = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    # Relationships
    project = relationship("Project", back_populates="indexing_jobs")
    user = relationship("User")

    __table_args__ = (
        Index("ix_jobs_project_status", "project_id", "status"),
    )
