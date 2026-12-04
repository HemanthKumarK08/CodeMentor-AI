import uuid
from sqlalchemy import Column, String, Text, DateTime, Enum, JSON, ForeignKey, func
from sqlalchemy.orm import relationship
from app.database.session import Base


class AnalysisReport(Base):
    __tablename__ = "analysis_reports"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    project_id = Column(String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    report_type = Column(
        Enum("ARCHITECTURE", "SECURITY", "DOCUMENTATION", "TEST_CASES", "DEBUG", name="report_type_enum"),
        nullable=False,
        index=True,
    )
    title = Column(String(255), nullable=False)
    summary = Column(Text, nullable=True)
    raw_output = Column(Text, nullable=False)
    structured_data = Column(JSON, nullable=True)
    status = Column(
        Enum("PENDING", "PROCESSING", "COMPLETED", "FAILED", name="report_status_enum"),
        default="PENDING",
        nullable=False,
    )
    created_at = Column(DateTime, server_default=func.now(), nullable=False)
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now(), nullable=False)

    # Relationships
    project = relationship("Project", back_populates="reports")

    def __repr__(self) -> str:
        return f"<AnalysisReport(id='{self.id}', type='{self.report_type}', status='{self.status}')>"
