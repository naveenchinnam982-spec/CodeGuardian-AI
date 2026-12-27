from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field, field_validator

SeverityLevel = Literal["Critical", "High", "Medium", "Low", "Informational"]
IssueCategory = Literal["Syntax Error", "Bug", "Security", "Performance", "Code Quality", "Suggestion"]
ConfidenceLevel = Literal["High", "Medium", "Low"]
VerificationType = Literal["Confirmed static analysis", "AI identified", "Informational suggestion"]
RiskLevel = Literal["Critical", "High", "Medium", "Low", "Minimal", "Unknown"]
AnalysisMode = Literal[
    "complete",
    "errors",
    "bugs",
    "security",
    "performance",
    "quality",
    "optimize",
    "fix",
    "explain",
]


class DetectionInfo(BaseModel):
    language: str
    display_name: str
    recognized: bool
    confidence: int = Field(ge=0, le=100)
    detection_method: str
    file_extension: Optional[str] = None
    monaco_language: str = "plaintext"
    frameworks: List[str] = Field(default_factory=list)
    mixed_languages: List[str] = Field(default_factory=list)
    is_valid_source_code: bool = True
    extension_conflict: bool = False
    conflict_message: Optional[str] = None
    reason: str = ""
    candidates: List[Dict[str, Any]] = Field(default_factory=list)


class CodeIssue(BaseModel):
    id: str = Field(..., min_length=1, max_length=64)
    title: str = Field(..., min_length=1, max_length=200)
    category: IssueCategory
    severity: SeverityLevel
    line_number: Optional[int] = Field(default=None, ge=1)
    column_number: Optional[int] = Field(default=None, ge=1)
    end_line_number: Optional[int] = Field(default=None, ge=1)
    code_snippet: Optional[str] = Field(default=None, max_length=500)
    file_path: Optional[str] = Field(default=None, max_length=500)
    rule_id: Optional[str] = Field(default=None, max_length=100)
    tool: Optional[str] = Field(default=None, max_length=64)
    description: str = Field(..., min_length=1)
    reason: Optional[str] = None
    impact: str = Field(default="May affect correctness, security, or maintainability.")
    recommendation: str = Field(default="Review and refactor the flagged code.")
    code_example: Optional[str] = None
    reference_url: Optional[str] = None
    confidence: ConfidenceLevel = "Medium"
    verification: VerificationType = "AI identified"


class AnalyzerStatus(BaseModel):
    name: str
    executed: bool
    status: Literal["executed", "unavailable", "unsupported", "error"]
    message: str
    findings_count: int = 0


class CodeExplanationSection(BaseModel):
    title: str
    line_range: Optional[str] = None
    explanation: str


class ExplanationResult(BaseModel):
    overview: str
    time_complexity: Optional[str] = None
    space_complexity: Optional[str] = None
    key_concepts: List[str] = Field(default_factory=list)
    line_by_line: List[CodeExplanationSection] = Field(default_factory=list)
    potential_pitfalls: List[str] = Field(default_factory=list)
    optimization_ideas: List[str] = Field(default_factory=list)


class VerificationResult(BaseModel):
    original_language: str
    fixed_language: str
    issues_before: int
    issues_after: int
    fixed_issues: List[CodeIssue] = Field(default_factory=list)
    remaining_issues: List[CodeIssue] = Field(default_factory=list)
    new_issues: List[CodeIssue] = Field(default_factory=list)
    static_analyzers: List[AnalyzerStatus] = Field(default_factory=list)
    status: Literal["improved", "no_change", "regressed", "no_static_issues"]
    validation_label: Optional[str] = None
    summary: str
    ai_status: Literal["completed", "not_configured", "failed", "skipped"] = "skipped"
    disclaimer: str = (
        "Verification reflects available static checks and AI review (if configured). "
        "Zero reported issues does not guarantee code is 100% bug-free or secure."
    )


class AnalysisResult(BaseModel):
    summary: str
    language: str
    detection: Optional[DetectionInfo] = None
    quality_score: int = Field(ge=0, le=100)
    risk_level: RiskLevel
    total_issues: int = Field(ge=0)
    syntax_errors: List[CodeIssue] = Field(default_factory=list)
    bugs: List[CodeIssue] = Field(default_factory=list)
    security_issues: List[CodeIssue] = Field(default_factory=list)
    performance_issues: List[CodeIssue] = Field(default_factory=list)
    quality_issues: List[CodeIssue] = Field(default_factory=list)
    suggestions: List[CodeIssue] = Field(default_factory=list)
    corrected_code: Optional[str] = None
    change_summary: List[str] = Field(default_factory=list)
    validation: Optional[VerificationResult] = None
    explanation: Optional[ExplanationResult] = None
    static_analyzers: List[AnalyzerStatus] = Field(default_factory=list)
    ai_status: Literal["completed", "not_configured", "failed", "skipped"] = "not_configured"
    ai_provider: Optional[str] = None
    ai_model: Optional[str] = None
    ai_error: Optional[str] = None
    disclaimer: str = (
        "AI-generated findings are potential issues requiring human review. "
        "No findings does not guarantee software is free of bugs or vulnerabilities."
    )


class DetectLanguageRequest(BaseModel):
    code: str = Field(..., max_length=150_000)
    filename: Optional[str] = Field(default=None, max_length=255)
    use_ai_fallback: bool = False


class AnalysisRequest(BaseModel):
    code: str = Field(..., description="Source code to analyze")
    language: Optional[str] = Field(default=None, max_length=32)
    filename: Optional[str] = Field(default=None, max_length=255)
    mode: AnalysisMode = "complete"
    description: Optional[str] = Field(default=None, max_length=2000)
    question: Optional[str] = Field(default=None, max_length=2000)
    store_source_code: bool = False
    include_static_analysis: bool = True

    @field_validator("code")
    @classmethod
    def validate_non_empty(cls, v: str) -> str:
        if not v or not v.strip():
            raise ValueError("Source code cannot be empty.")
        return v


class FixRequest(BaseModel):
    code: str = Field(..., min_length=1)
    language: Optional[str] = Field(default=None, max_length=32)
    filename: Optional[str] = Field(default=None, max_length=255)
    issues: List[CodeIssue] = Field(default_factory=list)
    target_issue_id: Optional[str] = Field(default=None, max_length=64)
    instructions: Optional[str] = Field(default=None, max_length=1500)


class FixResponse(BaseModel):
    language: str
    corrected_code: Optional[str] = None
    change_summary: List[str] = Field(default_factory=list)
    issues_fixed_count: int = 0
    validation_status: Optional[str] = None
    validation_summary: Optional[str] = None
    ai_status: Literal["completed", "not_configured", "failed"]
    ai_model: Optional[str] = None
    ai_error: Optional[str] = None


class VerifyFixRequest(BaseModel):
    original_code: str = Field(..., min_length=1)
    corrected_code: str = Field(..., min_length=1)
    filename: Optional[str] = Field(default=None, max_length=255)
    language: Optional[str] = Field(default=None, max_length=32)
    original_issues: List[CodeIssue] = Field(default_factory=list)
    use_ai: bool = True


class AnalysisResponse(BaseModel):
    id: str
    filename: str
    language: str
    analysis_mode: AnalysisMode
    source_type: str
    repository_url: Optional[str] = None
    created_at: str
    source_stored: bool = False
    source_code: Optional[str] = None
    result: AnalysisResult


class HistorySummaryItem(BaseModel):
    id: str
    filename: str
    language: str
    analysis_mode: str
    summary: str
    quality_score: int
    risk_level: str
    total_issues: int
    bugs_count: int
    security_count: int
    critical_security_count: int
    performance_count: int
    quality_count: int
    source_type: str
    repository_url: Optional[str] = None
    ai_used: str
    source_stored: bool
    created_at: str


class HistoryListResponse(BaseModel):
    items: List[HistorySummaryItem]
    total: int


class DashboardStats(BaseModel):
    total_analyses: int
    total_bugs: int
    total_security_issues: int
    critical_security_issues: int
    average_quality_score: Optional[float] = None
    language_distribution: List[Dict[str, Any]]
    severity_distribution: List[Dict[str, Any]]
    activity_timeline: List[Dict[str, Any]]
    recent_analyses: List[HistorySummaryItem]
    latest_security_findings: List[CodeIssue]


class AIStatusResponse(BaseModel):
    provider: str
    configured: bool
    model: Optional[str] = None
    status: Literal["configured", "not_configured"]
    message: str
    static_analyzers_available: Dict[str, bool]


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(..., min_length=1, max_length=6000)


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=4000)
    code: Optional[str] = Field(default=None, max_length=100_000)
    language: Optional[str] = Field(default=None, max_length=32)
    analysis_summary: Optional[str] = Field(default=None, max_length=4000)
    findings: List[Dict[str, Any]] = Field(default_factory=list)
    history: List[ChatMessage] = Field(default_factory=list)


class ChatResponse(BaseModel):
    reply: str
    model: str
    provider: str


class RepoInspectRequest(BaseModel):
    url: str = Field(..., min_length=10, max_length=500)


class RepoFileItem(BaseModel):
    path: str
    size: int
    language: str
    sha: str


class RepoInspectResponse(BaseModel):
    owner: str
    repo: str
    full_name: str
    description: Optional[str] = None
    default_branch: str
    stars: int
    language: Optional[str] = None
    html_url: str
    files: List[RepoFileItem]
    truncated: bool = False
    rate_limit_remaining: Optional[int] = None


class RepoAnalyzeRequest(BaseModel):
    url: str = Field(..., min_length=10, max_length=500)
    files: List[str] = Field(..., min_length=1, max_length=10)
    mode: AnalysisMode = "complete"
    store_source_code: bool = False


class FileAnalysisOutcome(BaseModel):
    file_path: str
    language: str
    analysis_id: Optional[str] = None
    result: Optional[AnalysisResult] = None
    error: Optional[str] = None


class RepoAnalyzeResponse(BaseModel):
    repository_url: str
    full_name: str
    default_branch: str
    files_analyzed: int
    total_issues: int
    average_quality_score: Optional[float] = None
    risk_level: RiskLevel
    summary: str
    file_results: List[FileAnalysisOutcome]
    analysis_id: str


class ZipFileEntry(BaseModel):
    path: str
    size: int
    language: str


class ZipUploadResponse(BaseModel):
    upload_id: str
    archive_name: str
    files: List[ZipFileEntry]
    skipped_count: int
    total_extracted_bytes: int


class ZipAnalyzeRequest(BaseModel):
    upload_id: str = Field(..., min_length=8, max_length=64)
    files: List[str] = Field(..., min_length=1, max_length=15)
    mode: AnalysisMode = "complete"
    store_source_code: bool = False


class ReportRequest(BaseModel):
    analysis_id: Optional[str] = None
    result: Optional[AnalysisResult] = None
    filename: Optional[str] = "untitled"
    analysis_mode: Optional[str] = "complete"
    repository_url: Optional[str] = None
