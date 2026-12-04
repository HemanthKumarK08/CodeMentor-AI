from typing import List, Optional, Dict, Any, Literal
from pydantic import BaseModel, Field


class TestCaseItem(BaseModel):
    id: str
    test_id: str  # TC-01, TC-02
    title: str
    category: str  # UNIT, INTEGRATION, API, EDGE_CASE, REGRESSION, SECURITY
    priority: str = "MEDIUM"  # HIGH, MEDIUM, LOW
    preconditions: Optional[str] = None
    input_data: Optional[str] = None
    expected_output: Optional[str] = None
    assertion_strategy: Optional[str] = None
    evidence: Optional[Dict[str, Any]] = None


class GenerateTestSuiteRequest(BaseModel):
    target_type: Literal["FILE", "SYMBOL", "API", "REGRESSION", "SECURITY"] = "FILE"
    target_identifier: str
    framework: Optional[str] = None
    categories: List[str] = Field(default_factory=lambda: ["UNIT", "EDGE_CASE"])
    test_count: int = 5


class TestSuiteDetailResponse(BaseModel):
    id: str
    project_id: str
    title: str
    framework: str
    target_type: str
    target_identifier: str
    quality_score: int = 0
    test_cases: List[TestCaseItem] = Field(default_factory=list)
    created_at: str


class TestSuiteSummaryResponse(BaseModel):
    id: str
    project_id: str
    title: str
    framework: str
    target_type: str
    target_identifier: str
    quality_score: int
    test_case_count: int
    created_at: str


class TestScriptResponse(BaseModel):
    id: str
    suite_id: str
    filename: str
    framework: str
    script_content: str
    content_hash: str
    safety_status: str  # STATIC_CHECKS_PASSED, UNSAFE_REJECTED
    approval_status: str  # PENDING, APPROVED_WRITTEN, REJECTED
    created_at: str


class TestQualityReportResponse(BaseModel):
    suite_id: str
    quality_score: int
    assertion_density: float
    edge_case_ratio: float
    negative_test_ratio: float
    missing_scenarios: List[str] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)
    improvement_advice: str


class ApproveScriptRequest(BaseModel):
    approved: bool = True


class ApproveScriptResponse(BaseModel):
    status: str
    script_id: str
    destination_file: str
    backup_reference: Optional[str] = None
    file_hash: str


class FrameworkDetectResponse(BaseModel):
    detected_framework: str
    language: str
    build_tool: str
    manifest_path: Optional[str] = None
    recommended_command: str
    installed_test_libraries: List[str] = Field(default_factory=list)
