from typing import List, Dict, Any, Optional
from pydantic import BaseModel, Field


class IssueItem(BaseModel):
    id: str
    session_id: Optional[str] = None
    title: str
    issue_type: str = "static_analysis"  # static_analysis, runtime_stacktrace, logic_defect, resource_leak
    severity: str = "MEDIUM"  # CRITICAL, HIGH, MEDIUM, LOW
    confidence: float = 1.0
    file_path: str
    start_line: int
    end_line: int
    description: str
    code_snippet: Optional[str] = None
    status: str = "OPEN"  # OPEN, INVESTIGATING, PATCHED, RESOLVED, IGNORED
    evidence: Dict[str, Any] = Field(default_factory=dict)


class AnalyzeRequest(BaseModel):
    file_path: Optional[str] = None
    severity_threshold: str = "LOW"


class AnalyzeResponse(BaseModel):
    session_id: str
    project_id: str
    total_issues: int = 0
    critical: int = 0
    high: int = 0
    medium: int = 0
    low: int = 0
    issues: List[IssueItem] = Field(default_factory=list)


class StackFrame(BaseModel):
    file_path: str
    class_name: Optional[str] = None
    method_name: Optional[str] = None
    line_number: int
    is_internal: bool = True
    source_snippet: Optional[str] = None


class StackTraceAnalysisRequest(BaseModel):
    stacktrace_text: str


class StackTraceAnalysisResponse(BaseModel):
    error_type: str
    error_message: str
    matched_frames: List[StackFrame] = Field(default_factory=list)
    primary_frame: Optional[StackFrame] = None
    root_cause_summary: str
    confidence: float = 0.95
    suggested_investigation: List[str] = Field(default_factory=list)


class ExplainBugRequest(BaseModel):
    issue_id: Optional[str] = None
    stacktrace_text: Optional[str] = None
    file_path: Optional[str] = None
    line_number: Optional[int] = None
    query: Optional[str] = "What is the root cause and how should I fix this bug?"


class CitationRef(BaseModel):
    file_path: str
    start_line: int
    end_line: int
    symbol_name: Optional[str] = None


class ExplainBugResponse(BaseModel):
    summary: str
    root_cause: str
    explanation: str
    affected_components: List[str] = Field(default_factory=list)
    citations: List[CitationRef] = Field(default_factory=list)
    suggested_fix: str
    confidence: float = 0.95
    limitations: Optional[str] = None


class FixGenerateRequest(BaseModel):
    issue_id: Optional[str] = None
    file_path: Optional[str] = None
    line_number: Optional[int] = None
    error_context: Optional[str] = None


class PatchItem(BaseModel):
    id: str
    issue_id: Optional[str] = None
    project_id: str
    file_path: str
    original_hash: str
    original_content: str
    proposed_content: str
    start_line: int
    end_line: int
    explanation: str
    side_effects: Optional[str] = None
    suggested_tests: List[str] = Field(default_factory=list)
    validation_status: str = "VALID"  # PENDING, VALID, INVALID
    approval_status: str = "PENDING"  # PENDING, APPROVED, REJECTED, ROLLED_BACK


class ValidatePatchResponse(BaseModel):
    patch_id: str
    is_valid: bool
    validation_status: str  # VALID, INVALID
    reason: str


class ApplyPatchRequest(BaseModel):
    patch_id: str
    approved: bool = True


class ApplyPatchResponse(BaseModel):
    status: str
    patch_id: str
    file_path: str
    original_hash: str
    updated_hash: str
    backup_reference: str
    index_invalidated: bool = True


class RollbackRequest(BaseModel):
    patch_id: str
    confirmed: bool = True


class RollbackResponse(BaseModel):
    status: str
    patch_id: str
    file_path: str
    restored_hash: str
    backup_reference: str


class TestPreviewResponse(BaseModel):
    discovered_tests: List[str] = Field(default_factory=list)
    proposed_command: str
    working_dir: str
    requires_approval: bool = True
    side_effects_warning: str
    sandbox_available: bool = False
    sandbox_type: str = "none"
    runtime_disabled_reason: Optional[str] = None
    manual_execution_instructions: Optional[str] = None
    network_policy: str = "DISABLED"
    filesystem_policy: str = "READ_ONLY"
    timeout_seconds: int = 15
    memory_limit: str = "512MB"


class TestExecuteRequest(BaseModel):
    command: str
    user_confirmed: bool = False


class TestExecuteResponse(BaseModel):
    command: str
    status: str  # PASSED, FAILED, TIMED_OUT, REJECTED, EXECUTION_DISABLED
    sandbox_available: bool = False
    sandbox_type: str = "none"
    output: str
    error_output: Optional[str] = None
    duration_ms: int = 0
    passed_tests: int = 0
    failed_tests: int = 0
    manual_command: Optional[str] = None


class DebuggerDashboardMetrics(BaseModel):
    total_issues: int = 0
    critical: int = 0
    high: int = 0
    medium: int = 0
    low: int = 0
    issues_fixed: int = 0
    pending_fixes: int = 0
    last_analysis_time: Optional[str] = None
