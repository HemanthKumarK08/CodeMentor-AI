import uuid
from datetime import datetime
from sqlalchemy import Column, String, Integer, BigInteger, DateTime, ForeignKey, JSON, Text
from sqlalchemy.dialects.mysql import MEDIUMTEXT
from sqlalchemy.orm import relationship

from app.database.session import Base


class GeneratedTestSuite(Base):
    """Represents a generated test suite targeted at a file, symbol, or API endpoint."""
    __tablename__ = "generated_test_suites"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    project_id = Column(String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(BigInteger, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    title = Column(String(255), nullable=False)
    framework = Column(String(32), nullable=False)  # pytest, junit5, vitest, jest
    target_type = Column(String(32), nullable=False, index=True)  # FILE, SYMBOL, API, REGRESSION, SECURITY
    target_identifier = Column(String(255), nullable=False)
    quality_score = Column(Integer, nullable=False, default=0)
    quality_report = Column(JSON, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    project = relationship("Project", back_populates="generated_test_suites")
    user = relationship("User", backref="generated_test_suites")
    test_cases = relationship("GeneratedTestCase", back_populates="suite", cascade="all, delete-orphan")
    test_scripts = relationship("GeneratedTestScript", back_populates="suite", cascade="all, delete-orphan")


class GeneratedTestCase(Base):
    """Stores individual structured test specifications belonging to a suite."""
    __tablename__ = "generated_test_cases"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    suite_id = Column(String(36), ForeignKey("generated_test_suites.id", ondelete="CASCADE"), nullable=False, index=True)
    test_id = Column(String(64), nullable=False)  # TC-01, TC-02
    title = Column(String(255), nullable=False)
    category = Column(String(32), nullable=False)  # UNIT, INTEGRATION, API, EDGE_CASE, REGRESSION, SECURITY
    priority = Column(String(16), nullable=False, default="MEDIUM")  # HIGH, MEDIUM, LOW
    preconditions = Column(Text, nullable=True)
    input_data = Column(Text, nullable=True)
    expected_output = Column(Text, nullable=True)
    assertion_strategy = Column(Text, nullable=True)
    evidence = Column(JSON, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    suite = relationship("GeneratedTestSuite", back_populates="test_cases")


class GeneratedTestScript(Base):
    """Stores executable test scripts synthesized from test cases."""
    __tablename__ = "generated_test_scripts"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    suite_id = Column(String(36), ForeignKey("generated_test_suites.id", ondelete="CASCADE"), nullable=False, index=True)
    filename = Column(String(255), nullable=False)
    framework = Column(String(32), nullable=False)
    script_content = Column(Text().with_variant(MEDIUMTEXT, "mysql"), nullable=False)
    content_hash = Column(String(64), nullable=False, index=True)
    safety_status = Column(String(32), nullable=False, default="STATIC_CHECKS_PASSED")  # STATIC_CHECKS_PASSED, UNSAFE_REJECTED
    approval_status = Column(String(32), nullable=False, default="PENDING")  # PENDING, APPROVED_WRITTEN, REJECTED
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    suite = relationship("GeneratedTestSuite", back_populates="test_scripts")
