import os
import uuid
import hashlib
import logging
import tempfile
from datetime import datetime
from typing import List, Optional, Dict, Any
from fastapi import HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import desc

from app.models.project import Project
from app.models.repository_symbol import RepositorySymbol
from app.models.repository_file import RepositoryFile
from app.models.test_generation import (
    GeneratedTestSuite,
    GeneratedTestCase,
    GeneratedTestScript,
)
from app.test_generation.test_generation_schemas import (
    TestCaseItem,
    GenerateTestSuiteRequest,
    TestSuiteDetailResponse,
    TestSuiteSummaryResponse,
    TestScriptResponse,
    TestQualityReportResponse,
    ApproveScriptRequest,
    ApproveScriptResponse,
    FrameworkDetectResponse,
)
from app.test_generation.test_framework_detector import TestFrameworkDetector
from app.test_generation.test_case_generator import TestCaseGenerator
from app.test_generation.test_script_generator import TestScriptGenerator
from app.test_generation.test_quality_analyzer import TestQualityAnalyzer
from app.test_generation.test_safety_validator import TestSafetyValidator
from app.debugger.patch_manager import PatchManager

logger = logging.getLogger("codementor.test_generation.service")


class TestGenerationService:
    """Orchestrates test case generation, script synthesis, static safety validation, and safe approval writing."""

    @classmethod
    def verify_project_access(cls, db: Session, project_id: str, user_id: int) -> Project:
        """Verifies that the target project exists and belongs to the authenticated user."""
        project = db.query(Project).filter(Project.id == project_id).first()
        if not project:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found.")
        if project.user_id != user_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied. You do not own this project.",
            )
        return project

    @classmethod
    def detect_framework(cls, db: Session, project_id: str, user_id: int) -> FrameworkDetectResponse:
        """Detects the idiomatic test runner and library conventions for the project."""
        project = cls.verify_project_access(db, project_id, user_id)
        return TestFrameworkDetector.detect(project.local_path)

    @classmethod
    def generate_test_suite(
        cls,
        db: Session,
        project_id: str,
        user_id: int,
        req: GenerateTestSuiteRequest,
    ) -> TestSuiteDetailResponse:
        """Synthesizes structured test case specifications conforming to repository code."""
        project = cls.verify_project_access(db, project_id, user_id)

        # Detect framework if omitted
        framework = req.framework
        if not framework:
            fw_info = TestFrameworkDetector.detect(project.local_path)
            framework = fw_info.detected_framework

        # Read target source code if available
        target_source: Optional[str] = None
        target_path = os.path.join(project.local_path, req.target_identifier)
        if os.path.isfile(target_path):
            try:
                with open(target_path, "r", encoding="utf-8", errors="replace") as f:
                    target_source = f.read()
            except Exception as e:
                logger.warning(f"Could not read source file {target_path}: {e}")

        # Retrieve AST symbols if available
        symbols_data: List[Dict[str, Any]] = []
        try:
            db_symbols = (
                db.query(RepositorySymbol)
                .join(RepositoryFile, RepositorySymbol.repository_file_id == RepositoryFile.id)
                .filter(
                    RepositorySymbol.project_id == project_id,
                    RepositoryFile.file_path == req.target_identifier,
                )
                .limit(20)
                .all()
            )
            for s in db_symbols:
                symbols_data.append({
                    "name": s.symbol_name,
                    "kind": s.symbol_type,
                    "start_line": s.start_line,
                    "end_line": s.end_line,
                })
        except Exception as e:
            logger.debug(f"Could not retrieve AST symbols for test generation: {e}")

        # Synthesize test cases
        test_cases = TestCaseGenerator.generate_cases(
            project_root=project.local_path,
            target_type=req.target_type,
            target_identifier=req.target_identifier,
            framework=framework,
            categories=req.categories,
            test_count=req.test_count,
            target_source=target_source,
            symbols=symbols_data,
        )

        # Evaluate quality report
        suite_id = str(uuid.uuid4())
        quality_report = TestQualityAnalyzer.analyze_suite(
            suite_id=suite_id,
            test_cases=test_cases,
        )

        title = f"{os.path.basename(req.target_identifier)} Test Suite ({framework})"

        # Persist suite and cases
        db_suite = GeneratedTestSuite(
            id=suite_id,
            project_id=project_id,
            user_id=user_id,
            title=title,
            framework=framework,
            target_type=req.target_type,
            target_identifier=req.target_identifier,
            quality_score=quality_report.quality_score,
            quality_report=quality_report.model_dump(),
        )
        db.add(db_suite)

        db_cases = []
        for tc in test_cases:
            db_case = GeneratedTestCase(
                id=tc.id,
                suite_id=suite_id,
                test_id=tc.test_id,
                title=tc.title,
                category=tc.category,
                priority=tc.priority,
                preconditions=tc.preconditions,
                input_data=tc.input_data,
                expected_output=tc.expected_output,
                assertion_strategy=tc.assertion_strategy,
                evidence=tc.evidence,
            )
            db.add(db_case)
            db_cases.append(db_case)

        db.commit()
        db.refresh(db_suite)

        return TestSuiteDetailResponse(
            id=db_suite.id,
            project_id=project_id,
            title=db_suite.title,
            framework=db_suite.framework,
            target_type=db_suite.target_type,
            target_identifier=db_suite.target_identifier,
            quality_score=db_suite.quality_score,
            test_cases=test_cases,
            created_at=db_suite.created_at.isoformat(),
        )

    @classmethod
    def list_test_suites(cls, db: Session, project_id: str, user_id: int) -> List[TestSuiteSummaryResponse]:
        """Lists all generated test suites for a project."""
        cls.verify_project_access(db, project_id, user_id)
        suites = (
            db.query(GeneratedTestSuite)
            .filter(GeneratedTestSuite.project_id == project_id)
            .order_by(desc(GeneratedTestSuite.created_at))
            .all()
        )
        result = []
        for s in suites:
            count = len(s.test_cases)
            result.append(
                TestSuiteSummaryResponse(
                    id=s.id,
                    project_id=s.project_id,
                    title=s.title,
                    framework=s.framework,
                    target_type=s.target_type,
                    target_identifier=s.target_identifier,
                    quality_score=s.quality_score,
                    test_case_count=count,
                    created_at=s.created_at.isoformat(),
                )
            )
        return result

    @classmethod
    def get_test_suite(cls, db: Session, project_id: str, user_id: int, suite_id: str) -> TestSuiteDetailResponse:
        """Retrieves details of a test suite including structured test cases."""
        cls.verify_project_access(db, project_id, user_id)
        suite = (
            db.query(GeneratedTestSuite)
            .filter(GeneratedTestSuite.id == suite_id, GeneratedTestSuite.project_id == project_id)
            .first()
        )
        if not suite:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Test suite not found.")

        cases = [
            TestCaseItem(
                id=c.id,
                test_id=c.test_id,
                title=c.title,
                category=c.category,
                priority=c.priority,
                preconditions=c.preconditions,
                input_data=c.input_data,
                expected_output=c.expected_output,
                assertion_strategy=c.assertion_strategy,
                evidence=c.evidence,
            )
            for c in suite.test_cases
        ]

        return TestSuiteDetailResponse(
            id=suite.id,
            project_id=suite.project_id,
            title=suite.title,
            framework=suite.framework,
            target_type=suite.target_type,
            target_identifier=suite.target_identifier,
            quality_score=suite.quality_score,
            test_cases=cases,
            created_at=suite.created_at.isoformat(),
        )

    @classmethod
    def generate_test_script(
        cls,
        db: Session,
        project_id: str,
        user_id: int,
        suite_id: str,
    ) -> TestScriptResponse:
        """Synthesizes executable test script code from structured test cases."""
        project = cls.verify_project_access(db, project_id, user_id)
        suite = (
            db.query(GeneratedTestSuite)
            .filter(GeneratedTestSuite.id == suite_id, GeneratedTestSuite.project_id == project_id)
            .first()
        )
        if not suite:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Test suite not found.")

        # Read source code snippet
        target_source: Optional[str] = None
        target_path = os.path.join(project.local_path, suite.target_identifier)
        if os.path.isfile(target_path):
            try:
                with open(target_path, "r", encoding="utf-8", errors="replace") as f:
                    target_source = f.read()
            except Exception as e:
                logger.warning(f"Could not read source file {target_path}: {e}")

        cases = [
            TestCaseItem(
                id=c.id,
                test_id=c.test_id,
                title=c.title,
                category=c.category,
                priority=c.priority,
                preconditions=c.preconditions,
                input_data=c.input_data,
                expected_output=c.expected_output,
                assertion_strategy=c.assertion_strategy,
                evidence=c.evidence,
            )
            for c in suite.test_cases
        ]

        filename, script_content, content_hash = TestScriptGenerator.synthesize_script(
            target_identifier=suite.target_identifier,
            framework=suite.framework,
            test_cases=cases,
            target_source=target_source,
        )

        is_safe, safety_reason = TestSafetyValidator.validate_script_content(script_content)
        safety_status = "STATIC_CHECKS_PASSED" if is_safe else "UNSAFE_REJECTED"

        # Update quality report with script content analysis
        quality_rep = TestQualityAnalyzer.analyze_suite(
            suite_id=suite.id,
            test_cases=cases,
            script_content=script_content,
        )
        suite.quality_score = quality_rep.quality_score
        suite.quality_report = quality_rep.model_dump()

        script_record = GeneratedTestScript(
            id=str(uuid.uuid4()),
            suite_id=suite.id,
            filename=filename,
            framework=suite.framework,
            script_content=script_content,
            content_hash=content_hash,
            safety_status=safety_status,
            approval_status="PENDING",
        )
        db.add(script_record)
        db.commit()
        db.refresh(script_record)

        return TestScriptResponse(
            id=script_record.id,
            suite_id=script_record.suite_id,
            filename=script_record.filename,
            framework=script_record.framework,
            script_content=script_record.script_content,
            content_hash=script_record.content_hash,
            safety_status=script_record.safety_status,
            approval_status=script_record.approval_status,
            created_at=script_record.created_at.isoformat(),
        )

    @classmethod
    def get_test_script(
        cls,
        db: Session,
        project_id: str,
        user_id: int,
        script_id: str,
    ) -> TestScriptResponse:
        """Retrieves a specific synthesized test script."""
        cls.verify_project_access(db, project_id, user_id)
        script = db.query(GeneratedTestScript).filter(GeneratedTestScript.id == script_id).first()
        if not script:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Test script not found.")

        # Ensure suite belongs to project
        if script.suite.project_id != project_id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied.")

        return TestScriptResponse(
            id=script.id,
            suite_id=script.suite_id,
            filename=script.filename,
            framework=script.framework,
            script_content=script.script_content,
            content_hash=script.content_hash,
            safety_status=script.safety_status,
            approval_status=script.approval_status,
            created_at=script.created_at.isoformat(),
        )

    @classmethod
    def get_quality_report(
        cls,
        db: Session,
        project_id: str,
        user_id: int,
        suite_id: str,
    ) -> TestQualityReportResponse:
        """Retrieves quality metrics and improvement advice for a test suite."""
        cls.verify_project_access(db, project_id, user_id)
        suite = (
            db.query(GeneratedTestSuite)
            .filter(GeneratedTestSuite.id == suite_id, GeneratedTestSuite.project_id == project_id)
            .first()
        )
        if not suite:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Test suite not found.")

        if suite.quality_report:
            return TestQualityReportResponse(**suite.quality_report)

        # Recalculate if not cached
        cases = [
            TestCaseItem(
                id=c.id,
                test_id=c.test_id,
                title=c.title,
                category=c.category,
                priority=c.priority,
                preconditions=c.preconditions,
                input_data=c.input_data,
                expected_output=c.expected_output,
                assertion_strategy=c.assertion_strategy,
                evidence=c.evidence,
            )
            for c in suite.test_cases
        ]
        return TestQualityAnalyzer.analyze_suite(suite_id=suite.id, test_cases=cases)

    @classmethod
    def approve_and_write_script(
        cls,
        db: Session,
        project_id: str,
        user_id: int,
        script_id: str,
        req: ApproveScriptRequest,
    ) -> ApproveScriptResponse:
        """Validates approval, static safety, and writes test script safely to disk."""
        project = cls.verify_project_access(db, project_id, user_id)
        script = db.query(GeneratedTestScript).filter(GeneratedTestScript.id == script_id).first()
        if not script:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Test script not found.")

        if script.suite.project_id != project_id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied.")

        if not req.approved:
            script.approval_status = "REJECTED"
            db.commit()
            return ApproveScriptResponse(
                status="REJECTED",
                script_id=script.id,
                destination_file=script.filename,
                backup_reference=None,
                file_hash=script.content_hash,
            )

        # Enforce safety check
        if script.safety_status != "STATIC_CHECKS_PASSED":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot write unsafe script. Static safety violations detected.",
            )

        # Validate destination path boundary confinement
        is_safe_dest, dest_err = TestSafetyValidator.validate_destination_path(
            project.local_path, script.filename
        )
        if not is_safe_dest:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Security violation in destination path: {dest_err}",
            )

        abs_dest = os.path.abspath(os.path.join(project.local_path, script.filename))
        backup_ref: Optional[str] = None

        # If destination file already exists, create backup
        if os.path.exists(abs_dest):
            try:
                backup_ref, _ = PatchManager.create_backup(project.local_path, script.filename)
            except Exception as e:
                logger.warning(f"Could not create backup for existing file ({e}); proceeding with write.")

        # Ensure directory exists
        dest_dir = os.path.dirname(abs_dest)
        os.makedirs(dest_dir, exist_ok=True)

        # Atomic file write
        temp_fd, temp_path = tempfile.mkstemp(dir=dest_dir, prefix=".test_tmp_")
        try:
            with open(temp_fd, "w", encoding="utf-8") as tf:
                tf.write(script.script_content)
                tf.flush()
                os.fsync(tf.fileno())
            os.replace(temp_path, abs_dest)
        except Exception as e:
            if os.path.exists(temp_path):
                try:
                    os.remove(temp_path)
                except OSError:
                    pass
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Failed to write test file: {e}",
            )

        file_hash = hashlib.sha256(script.script_content.encode("utf-8")).hexdigest()
        script.approval_status = "APPROVED_WRITTEN"
        db.commit()

        return ApproveScriptResponse(
            status="APPROVED_WRITTEN",
            script_id=script.id,
            destination_file=script.filename,
            backup_reference=backup_ref,
            file_hash=file_hash,
        )
