import uuid
from datetime import datetime
from sqlalchemy import Column, String, Integer, BigInteger, DateTime, ForeignKey, JSON, Text
from sqlalchemy.dialects.mysql import MEDIUMTEXT
from sqlalchemy.orm import relationship

from app.database.session import Base


class GeneratedDocument(Base):
    """Stores generated technical documentation documents and their versions."""
    __tablename__ = "generated_documents"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    project_id = Column(String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(BigInteger, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    doc_type = Column(String(32), nullable=False, index=True)  # README, API, ARCHITECTURE, CODE, DATABASE, TDD
    title = Column(String(255), nullable=False)
    content_markdown = Column(Text().with_variant(MEDIUMTEXT, "mysql"), nullable=False)
    version = Column(Integer, nullable=False, default=1)
    generation_metadata = Column(JSON, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    project = relationship("Project", back_populates="generated_documents")
    user = relationship("User", backref="generated_documents")
