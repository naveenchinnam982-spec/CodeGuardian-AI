export type SeverityLevel = 'Critical' | 'High' | 'Medium' | 'Low' | 'Informational';
export type IssueCategory = 'Syntax Error' | 'Bug' | 'Security' | 'Performance' | 'Code Quality' | 'Suggestion';
export type RiskLevel = 'Critical' | 'High' | 'Medium' | 'Low' | 'Minimal' | 'Unknown';
export type AnalysisMode =
  | 'complete'
  | 'errors'
  | 'bugs'
  | 'security'
  | 'performance'
  | 'quality'
  | 'optimize'
  | 'fix'
  | 'explain';

export interface DetectionInfo {
  language: string;
  display_name: string;
  recognized: boolean;
  confidence: number;
  detection_method: string;
  file_extension?: string | null;
  monaco_language: string;
  frameworks: string[];
  mixed_languages: string[];
  is_valid_source_code: boolean;
  extension_conflict: boolean;
  conflict_message?: string | null;
  reason: string;
  candidates: Array<{ language: string; score: number }>;
}

export interface CodeIssue {
  id: string;
  title: string;
  category: IssueCategory;
  severity: SeverityLevel;
  line_number?: number | null;
  column_number?: number | null;
  end_line_number?: number | null;
  code_snippet?: string | null;
  file_path?: string | null;
  rule_id?: string | null;
  tool?: string | null;
  description: string;
  reason?: string | null;
  impact: string;
  recommendation: string;
  code_example?: string | null;
  reference_url?: string | null;
  confidence: 'High' | 'Medium' | 'Low';
  verification: 'Confirmed static analysis' | 'AI identified' | 'Informational suggestion';
}

export interface AnalyzerStatus {
  name: string;
  executed: boolean;
  status: 'executed' | 'unavailable' | 'unsupported' | 'error';
  message: string;
  findings_count: number;
}

export interface ExplanationSection {
  title: string;
  line_range?: string | null;
  explanation: string;
}

export interface ExplanationResult {
  overview: string;
  time_complexity?: string | null;
  space_complexity?: string | null;
  key_concepts: string[];
  line_by_line: ExplanationSection[];
  potential_pitfalls: string[];
  optimization_ideas: string[];
}

export interface VerificationResult {
  original_language: string;
  fixed_language: string;
  issues_before: number;
  issues_after: number;
  fixed_issues: CodeIssue[];
  remaining_issues: CodeIssue[];
  new_issues: CodeIssue[];
  static_analyzers: AnalyzerStatus[];
  status: 'improved' | 'no_change' | 'regressed' | 'no_static_issues';
  validation_label?: string | null;
  summary: string;
  ai_status: 'completed' | 'not_configured' | 'failed' | 'skipped';
  disclaimer: string;
}

export interface FixResponse {
  language: string;
  corrected_code?: string | null;
  change_summary: string[];
  issues_fixed_count?: number;
  validation_status?: string | null;
  validation_summary?: string | null;
  ai_status: 'completed' | 'not_configured' | 'failed';
  ai_model?: string | null;
  ai_error?: string | null;
}

export interface AnalysisResult {
  summary: string;
  language: string;
  detection?: DetectionInfo | null;
  quality_score: number;
  risk_level: RiskLevel;
  total_issues: number;
  syntax_errors: CodeIssue[];
  bugs: CodeIssue[];
  security_issues: CodeIssue[];
  performance_issues: CodeIssue[];
  quality_issues: CodeIssue[];
  suggestions: CodeIssue[];
  corrected_code?: string | null;
  change_summary: string[];
  validation?: VerificationResult | null;
  explanation?: ExplanationResult | null;
  static_analyzers: AnalyzerStatus[];
  ai_status: 'completed' | 'not_configured' | 'failed' | 'skipped';
  ai_provider?: string | null;
  ai_model?: string | null;
  ai_error?: string | null;
  disclaimer: string;
}

export interface AnalysisResponse {
  id: string;
  filename: string;
  language: string;
  analysis_mode: AnalysisMode;
  source_type: string;
  repository_url?: string | null;
  created_at: string;
  source_stored: boolean;
  source_code?: string | null;
  result: AnalysisResult;
}

export interface HistorySummaryItem {
  id: string;
  filename: string;
  language: string;
  analysis_mode: string;
  summary: string;
  quality_score: number;
  risk_level: string;
  total_issues: number;
  bugs_count: number;
  security_count: number;
  critical_security_count: number;
  performance_count: number;
  quality_count: number;
  source_type: string;
  repository_url?: string | null;
  ai_used: string;
  source_stored: boolean;
  created_at: string;
}

export interface HistoryListResponse {
  items: HistorySummaryItem[];
  total: number;
}

export interface DashboardStats {
  total_analyses: number;
  total_bugs: number;
  total_security_issues: number;
  critical_security_issues: number;
  average_quality_score: number | null;
  language_distribution: Array<{ name: string; count: number }>;
  severity_distribution: Array<{ name: string; count: number }>;
  activity_timeline: Array<{ date: string; analyses: number; issues: number }>;
  recent_analyses: HistorySummaryItem[];
  latest_security_findings: CodeIssue[];
}

export interface AIStatusResponse {
  provider: string;
  configured: boolean;
  model?: string | null;
  status: 'configured' | 'not_configured';
  message: string;
  static_analyzers_available: Record<string, boolean>;
}

export interface HealthResponse {
  status: string;
  service: string;
  version: string;
  database_type: string;
  supported_languages: string[];
}

export interface LimitsResponse {
  max_code_size: number;
  max_upload_size_mb: number;
  max_zip_files: number;
  max_zip_extracted_mb: number;
  max_repo_files: number;
  store_source_code_default: boolean;
  rate_limit_per_minute: number;
  supported_languages: string[];
}

export interface RepoFileItem {
  path: string;
  size: number;
  language: string;
  sha: string;
}

export interface RepoInspectResponse {
  owner: string;
  repo: string;
  full_name: string;
  description?: string | null;
  default_branch: string;
  stars: number;
  language?: string | null;
  html_url: string;
  files: RepoFileItem[];
  truncated: boolean;
  rate_limit_remaining?: number | null;
}

export interface FileAnalysisOutcome {
  file_path: string;
  language: string;
  analysis_id?: string | null;
  result?: AnalysisResult | null;
  error?: string | null;
}

export interface RepoAnalyzeResponse {
  repository_url: string;
  full_name: string;
  default_branch: string;
  files_analyzed: number;
  total_issues: number;
  average_quality_score: number | null;
  risk_level: RiskLevel;
  summary: string;
  file_results: FileAnalysisOutcome[];
  analysis_id: string;
}

export interface ZipUploadResponse {
  upload_id: string;
  archive_name: string;
  files: Array<{ path: string; size: number; language: string }>;
  skipped_count: number;
  total_extracted_bytes: number;
}

export interface ChatMessage {
  role: 'user' | 'assistant';
  content: string;
}

export interface WebsiteFinding {
  id: string;
  title: string;
  category: string;
  severity: SeverityLevel;
  affected_url: string;
  description: string;
  evidence: string;
  recommendation: string;
}

export interface WebsiteScanSummary {
  id: string;
  url: string;
  status: 'queued' | 'running' | 'completed' | 'failed';
  progress: number;
  current_step: string;
  pages_scanned: number;
  response_time_ms: number;
  total_findings: number;
  critical_count: number;
  high_count: number;
  medium_count: number;
  low_count: number;
  info_count: number;
  error_message?: string | null;
  created_at: string;
  completed_at?: string | null;
}

export interface WebsiteScanDetail extends WebsiteScanSummary {
  results?: {
    url: string;
    pages: Array<{ url: string; status_code: number; response_time_ms: number; size_bytes: number; redirects: number }>;
    tls?: { valid?: boolean; expires_at?: string; days_remaining?: number; error?: string } | null;
    robots_txt?: boolean | null;
    sitemap_xml?: boolean | null;
    assets_checked: number;
    findings: WebsiteFinding[];
    checks_performed: string[];
    checks_not_performed: string[];
    disclaimer: string;
  } | null;
}

export interface WebsiteFixResponse {
  url: string;
  finding_title: string;
  explanation: string;
  affected_files: string[];
  steps: string[];
  example_fix: string;
  validation_status: string;
  model: string;
  note: string;
}

export interface ProjectUploadResponse {
  upload_id: string;
  archive_name: string;
  files: Array<{ path: string; size: number; language: string }>;
  skipped_count: number;
  total_extracted_bytes: number;
  frameworks: string[];
}

export interface ProjectFixResponse {
  file_path: string;
  language: string;
  original_code: string;
  corrected_code?: string | null;
  change_summary: string[];
  validation_status: string;
  validation_summary?: string;
  issues_before?: number;
  issues_after?: number;
  ai_error?: string;
}

export const SUPPORTED_LANGUAGES = [
  'Python',
  'Java',
  'JavaScript',
  'TypeScript',
  'C',
  'C++',
  'C#',
  'PHP',
  'Go',
  'Rust',
  'Kotlin',
  'Swift',
  'Ruby',
  'HTML',
  'CSS',
  'SCSS',
  'JSX',
  'TSX',
  'Vue',
  'Angular TypeScript',
  'JSON',
  'XML',
  'YAML',
  'SQL',
  'Bash',
  'PowerShell',
  'Shell',
  'R',
  'Dart',
  'Scala',
  'Perl',
  'Lua',
  'MATLAB',
  'React',
] as const;

export const MONACO_LANGUAGE_MAP: Record<string, string> = {
  Python: 'python',
  Java: 'java',
  C: 'c',
  'C++': 'cpp',
  JavaScript: 'javascript',
  TypeScript: 'typescript',
  'Angular TypeScript': 'typescript',
  JSX: 'javascript',
  TSX: 'typescript',
  React: 'javascript',
  HTML: 'html',
  CSS: 'css',
  SCSS: 'scss',
  PHP: 'php',
  Go: 'go',
  Rust: 'rust',
  Kotlin: 'kotlin',
  Swift: 'swift',
  'C#': 'csharp',
  Ruby: 'ruby',
  SQL: 'sql',
  Dart: 'dart',
  Shell: 'shell',
  Bash: 'shell',
  PowerShell: 'powershell',
  R: 'r',
  Scala: 'scala',
  Perl: 'perl',
  Lua: 'lua',
  MATLAB: 'plaintext',
  JSON: 'json',
  YAML: 'yaml',
  XML: 'xml',
  Vue: 'html',
};

export const LANGUAGE_EXT_MAP: Record<string, string> = {
  Python: '.py',
  Java: '.java',
  C: '.c',
  'C++': '.cpp',
  JavaScript: '.js',
  TypeScript: '.ts',
  'Angular TypeScript': '.component.ts',
  JSX: '.jsx',
  TSX: '.tsx',
  React: '.jsx',
  HTML: '.html',
  CSS: '.css',
  SCSS: '.scss',
  PHP: '.php',
  Go: '.go',
  Rust: '.rs',
  Kotlin: '.kt',
  Swift: '.swift',
  'C#': '.cs',
  Ruby: '.rb',
  SQL: '.sql',
  Dart: '.dart',
  Shell: '.sh',
  Bash: '.sh',
  PowerShell: '.ps1',
  R: '.R',
  Scala: '.scala',
  Perl: '.pl',
  Lua: '.lua',
  MATLAB: '.m',
  JSON: '.json',
  YAML: '.yaml',
  XML: '.xml',
  Vue: '.vue',
};

export const ANALYSIS_MODES: Array<{ value: AnalysisMode; label: string; description: string }> = [
  { value: 'complete', label: 'Automatic Complete Review', description: 'Syntax, bugs, security, perf & fix' },
  { value: 'errors', label: 'Find All Errors', description: 'Syntax, undefined vars, types & crashes' },
  { value: 'fix', label: 'Automatic Code Correction', description: 'Generate complete fixed code & diff' },
  { value: 'security', label: 'Security Scan', description: 'Vulnerabilities, secrets & unsafe calls' },
  { value: 'performance', label: 'Performance Analysis', description: 'Complexity, loops & bottlenecks' },
  { value: 'optimize', label: 'Code Optimization', description: 'Refactor for clarity & speed' },
  { value: 'explain', label: 'Explain Code', description: 'Line-by-line & complexity breakdown' },
];
