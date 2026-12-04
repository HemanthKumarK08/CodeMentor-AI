import uuid
from datetime import datetime
from sqlalchemy import Column, BigInteger, String, Integer, Float, Text, DateTime, JSON, ForeignKey, Index
from sqlalchemy.orm import relationship
from app.database.base import Base


class ArchitectureAnalysis(Base):
    """Stores high-level metadata and metrics for an architecture analysis run."""
    __tablename__ = "architecture_analyses"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    project_id = Column(String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(BigInteger, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    status = Column(String(32), default="PENDING", nullable=False, index=True)  # PENDING, ANALYZING, COMPLETED, FAILED
    analysis_version = Column(Integer, default=1, nullable=False)
    started_at = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True)
    error_message = Column(Text, nullable=True)
    summary_json = Column(JSON, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    # Relationships
    project = relationship("Project", back_populates="architecture_analyses")
    user = relationship("User")
    components = relationship("ArchitectureComponent", back_populates="analysis", cascade="all, delete-orphan")
    relationships = relationship("ArchitectureRelationship", back_populates="analysis", cascade="all, delete-orphan")
    diagrams = relationship("ArchitectureDiagram", back_populates="analysis", cascade="all, delete-orphan")

    __table_args__ = (
        Index("ix_arch_proj_status", "project_id", "status"),
    )


class ArchitectureComponent(Base):
    """Represents a discrete structural component in the codebase (module, class, interface, method, etc.)."""
    __tablename__ = "architecture_components"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    analysis_id = Column(String(36), ForeignKey("architecture_analyses.id", ondelete="CASCADE"), nullable=False, index=True)
    component_key = Column(String(500), nullable=False, index=True)  # e.g. "src/ui/GamePanel.java:GamePanel"
    component_name = Column(String(255), nullable=False, index=True)
    component_type = Column(String(64), nullable=False, index=True)  # module, package, class, interface, function, method, endpoint, table
    file_path = Column(String(500), nullable=True, index=True)
    start_line = Column(Integer, nullable=True)
    end_line = Column(Integer, nullable=True)
    description = Column(Text, nullable=True)
    confidence = Column(Float, default=1.0, nullable=False)
    metadata_json = Column(JSON, nullable=True)

    # Relationships
    analysis = relationship("ArchitectureAnalysis", back_populates="components")
    outgoing_relationships = relationship(
        "ArchitectureRelationship",
        foreign_keys="ArchitectureRelationship.source_component_id",
        back_populates="source_component",
        cascade="all, delete-orphan"
    )
    incoming_relationships = relationship(
        "ArchitectureRelationship",
        foreign_keys="ArchitectureRelationship.target_component_id",
        back_populates="target_component",
        cascade="all, delete-orphan"
    )

    __table_args__ = (
        Index("ix_arch_comp_type", "analysis_id", "component_type"),
        Index("ix_arch_comp_key", "analysis_id", "component_key"),
    )


class ArchitectureRelationship(Base):
    """Represents a directed architectural dependency or relationship between two components."""
    __tablename__ = "architecture_relationships"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    analysis_id = Column(String(36), ForeignKey("architecture_analyses.id", ondelete="CASCADE"), nullable=False, index=True)
    source_component_id = Column(String(36), ForeignKey("architecture_components.id", ondelete="CASCADE"), nullable=False, index=True)
    target_component_id = Column(String(36), ForeignKey("architecture_components.id", ondelete="CASCADE"), nullable=False, index=True)
    relationship_type = Column(String(64), nullable=False, index=True)  # imports, extends, implements, contains, calls, routes_to, references
    evidence_json = Column(JSON, nullable=True)  # { "source_file": "...", "line": 12, "statement": "import ui.GameFrame;" }
    confidence = Column(Float, default=1.0, nullable=False)

    # Relationships
    analysis = relationship("ArchitectureAnalysis", back_populates="relationships")
    source_component = relationship("ArchitectureComponent", foreign_keys=[source_component_id], back_populates="outgoing_relationships")
    target_component = relationship("ArchitectureComponent", foreign_keys=[target_component_id], back_populates="incoming_relationships")

    __table_args__ = (
        Index("ix_arch_rel_type", "analysis_id", "relationship_type"),
        Index("ix_arch_rel_edge", "source_component_id", "target_component_id"),
    )


class ArchitectureDiagram(Base):
    """Caches generated Mermaid DSL and diagram data for a specific diagram type."""
    __tablename__ = "architecture_diagrams"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    analysis_id = Column(String(36), ForeignKey("architecture_analyses.id", ondelete="CASCADE"), nullable=False, index=True)
    diagram_type = Column(String(64), nullable=False, index=True)  # architecture_system, module_dependencies, class_diagram, etc.
    mermaid_source = Column(Text, nullable=True)
    diagram_data = Column(JSON, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    # Relationships
    analysis = relationship("ArchitectureAnalysis", back_populates="diagrams")

    __table_args__ = (
        Index("ix_arch_diag_type", "analysis_id", "diagram_type", unique=True),
    )
