from typing import List
from fastapi import APIRouter, Depends, Path, HTTPException, status
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.models.user import User
from app.api.deps import get_current_user
from app.test_generation.test_generation_service import TestGenerationService
from app.test_generation.test_generation_schemas import (
    GenerateTestSuiteRequest,
    TestSuiteDetailResponse,
    TestSuiteSummaryResponse,
    TestScriptResponse,
    TestQualityReportResponse,
    ApproveScriptRequest,
    ApproveScriptResponse,
    FrameworkDetectResponse,
)

router = APIRouter(prefix="/projects/{project_id}/test-generation", tags=["Test Generator"])


@router.get("/framework", response_model=FrameworkDetectResponse)
def detect_project_test_framework(
    project_id: str = Path(..., description="UUID of the project"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Detects test framework, build runner, and installed test libraries for the project."""
    return TestGenerationService.detect_framework(db=db, project_id=project_id, user_id=current_user.id)


@router.post("/generate", response_model=TestSuiteDetailResponse)
def generate_test_suite(
    project_id: str = Path(..., description="UUID of the project"),
    req: GenerateTestSuiteRequest = GenerateTestSuiteRequest(target_identifier=""),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Synthesizes structured test case specifications across Unit, Integration, API, Edge Case, and Security."""
    return TestGenerationService.generate_test_suite(
        db=db, project_id=project_id, user_id=current_user.id, req=req
    )


@router.get("/suites", response_model=List[TestSuiteSummaryResponse])
def list_test_suites(
    project_id: str = Path(..., description="UUID of the project"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Lists all generated test suites for the project."""
    return TestGenerationService.list_test_suites(db=db, project_id=project_id, user_id=current_user.id)


@router.get("/suites/{suite_id}", response_model=TestSuiteDetailResponse)
def get_test_suite_detail(
    project_id: str = Path(..., description="UUID of the project"),
    suite_id: str = Path(..., description="UUID of the test suite"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Retrieves full test suite details and structured test cases."""
    return TestGenerationService.get_test_suite(
        db=db, project_id=project_id, user_id=current_user.id, suite_id=suite_id
    )


@router.post("/suites/{suite_id}/scripts/generate", response_model=TestScriptResponse)
def generate_test_script(
    project_id: str = Path(..., description="UUID of the project"),
    suite_id: str = Path(..., description="UUID of the test suite"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Synthesizes an executable test script from the suite's test cases and validates static safety."""
    return TestGenerationService.generate_test_script(
        db=db, project_id=project_id, user_id=current_user.id, suite_id=suite_id
    )


@router.get("/suites/{suite_id}/quality", response_model=TestQualityReportResponse)
def get_test_suite_quality(
    project_id: str = Path(..., description="UUID of the project"),
    suite_id: str = Path(..., description="UUID of the test suite"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Evaluates multi-dimensional test quality metrics (score, assertion density, edge coverage)."""
    return TestGenerationService.get_quality_report(
        db=db, project_id=project_id, user_id=current_user.id, suite_id=suite_id
    )


@router.get("/scripts/{script_id}", response_model=TestScriptResponse)
def get_test_script(
    project_id: str = Path(..., description="UUID of the project"),
    script_id: str = Path(..., description="UUID of the test script"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Retrieves a synthesized test script."""
    return TestGenerationService.get_test_script(
        db=db, project_id=project_id, user_id=current_user.id, script_id=script_id
    )


@router.post("/scripts/{script_id}/approve", response_model=ApproveScriptResponse)
def approve_and_write_script(
    project_id: str = Path(..., description="UUID of the project"),
    script_id: str = Path(..., description="UUID of the test script"),
    req: ApproveScriptRequest = ApproveScriptRequest(approved=True),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Explicitly approves or rejects a test script, writing verified safe scripts safely to disk."""
    return TestGenerationService.approve_and_write_script(
        db=db, project_id=project_id, user_id=current_user.id, script_id=script_id, req=req
    )
