import type {
  AIStatusResponse,
  AnalysisMode,
  AnalysisResponse,
  AnalysisResult,
  ChatMessage,
  CodeIssue,
  DashboardStats,
  DetectionInfo,
  FixResponse,
  HealthResponse,
  HistoryListResponse,
  LimitsResponse,
  ProjectFixResponse,
  ProjectUploadResponse,
  RepoAnalyzeResponse,
  RepoInspectResponse,
  VerificationResult,
  WebsiteFixResponse,
  WebsiteScanDetail,
  WebsiteScanSummary,
  ZipUploadResponse,
} from '../types/api';

function normalizeApiBase(raw: string | undefined): string {
  const cleaned = (raw || '').trim().replace(/\/+$/, '');
  // Guard against accidentally configuring VITE_API_BASE_URL with a trailing /api
  return cleaned.replace(/\/api$/i, '');
}

export const API_BASE_URL = normalizeApiBase(import.meta.env.VITE_API_BASE_URL);
export const IS_API_CONFIGURED = Boolean(API_BASE_URL) || Boolean(import.meta.env.DEV);

export class ApiError extends Error {
  status: number;
  constructor(message: string, status: number) {
    super(message);
    this.status = status;
  }
}

const DEFAULT_TIMEOUT_MS = 65_000;

function formatHttpError(status: number, path: string, serverDetail?: string): string {
  if (serverDetail) {
    if (status === 404 && serverDetail.toLowerCase() === 'not found') {
      return `API endpoint not found (${status}): ${API_BASE_URL || window.location.origin}${path}. Verify VITE_API_BASE_URL points to your FastAPI backend.`;
    }
    return serverDetail;
  }
  switch (status) {
    case 400:
    case 422:
      return 'Invalid API request. Please verify your source code input and try again.';
    case 401:
    case 403:
      return 'Backend rejected authentication or access. Verify GEMINI_API_KEY and CORS settings on the server.';
    case 404:
      return `API endpoint not found (404): ${API_BASE_URL || window.location.origin}${path}. Verify VITE_API_BASE_URL is set to your FastAPI backend URL in Netlify and redeploy.`;
    case 408:
    case 504:
      return 'Request timed out waiting for the backend server. Please retry in a moment.';
    case 429:
      return 'Rate limit or Gemini API quota exceeded. Please wait a moment and retry.';
    case 502:
      return 'AI service error: invalid or failed response from Gemini. Please retry.';
    case 503:
      return 'Backend or Gemini AI service is currently unavailable or not configured.';
    default:
      return `Server request failed (HTTP ${status}).`;
  }
}

async function request<T>(path: string, init?: RequestInit, timeoutMs = DEFAULT_TIMEOUT_MS): Promise<T> {
  if (import.meta.env.PROD && !API_BASE_URL) {
    throw new ApiError(
      'Backend API URL is not configured. In Netlify, set VITE_API_BASE_URL to your deployed Render FastAPI URL (no trailing slash), then trigger a new deploy.',
      0
    );
  }

  const timeoutController = new AbortController();
  const externalSignal = init?.signal;
  let timedOut = false;

  const timer = window.setTimeout(() => {
    timedOut = true;
    timeoutController.abort();
  }, timeoutMs);

  const onExternalAbort = () => timeoutController.abort();
  if (externalSignal) {
    if (externalSignal.aborted) {
      window.clearTimeout(timer);
      throw new DOMException('Request aborted', 'AbortError');
    }
    externalSignal.addEventListener('abort', onExternalAbort, { once: true });
  }

  const fullUrl = `${API_BASE_URL}${path}`;

  try {
    const res = await fetch(fullUrl, {
      ...init,
      signal: timeoutController.signal,
      headers: {
        ...(init?.body instanceof FormData ? {} : { 'Content-Type': 'application/json' }),
        ...(init?.headers || {}),
      },
    });

    const contentType = (res.headers.get('content-type') || '').toLowerCase();

    if (!res.ok) {
      let serverDetail: string | undefined;
      if (contentType.includes('application/json')) {
        try {
          const errBody = await res.json();
          if (errBody?.detail) serverDetail = String(errBody.detail);
        } catch {
          // ignore malformed error JSON
        }
      }
      throw new ApiError(formatHttpError(res.status, path, serverDetail), res.status);
    }

    if (!contentType.includes('application/json')) {
      throw new ApiError(
        `Received non-JSON response from ${fullUrl}. This usually means VITE_API_BASE_URL is pointing to the frontend host instead of the FastAPI backend.`,
        502
      );
    }

    return (await res.json()) as T;
  } catch (err) {
    if (err instanceof ApiError) throw err;
    if ((err as Error)?.name === 'AbortError' && !timedOut) throw err;
    if (timedOut) {
      throw new ApiError(
        'Request timed out. If the backend is waking up from idle sleep on Render, please wait a few seconds and retry.',
        408
      );
    }
    throw new ApiError(
      `Cannot reach the backend API (${API_BASE_URL || 'same-origin'}). Verify the FastAPI server is running and ALLOWED_ORIGINS includes ${window.location.origin}.`,
      0
    );
  } finally {
    window.clearTimeout(timer);
    if (externalSignal) {
      externalSignal.removeEventListener('abort', onExternalAbort);
    }
  }
}

export const api = {
  health: () => request<HealthResponse>('/api/health', undefined, 20_000),
  aiStatus: () => request<AIStatusResponse>('/api/ai/status', undefined, 20_000),
  testAI: () =>
    request<{ connected: boolean; provider: string; model: string; latency_ms: number }>(
      '/api/ai/test',
      { method: 'POST' },
      90_000
    ),
  limits: () => request<LimitsResponse>('/api/settings/limits', undefined, 20_000),
  dashboardStats: () => request<DashboardStats>('/api/dashboard/stats'),

  detectLanguage: (payload: { code: string; filename?: string; use_ai_fallback?: boolean }) =>
    request<DetectionInfo>('/api/detect-language', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  analyze: (
    payload: {
      code: string;
      language?: string | null;
      filename?: string;
      mode: AnalysisMode;
      description?: string;
      question?: string;
      store_source_code?: boolean;
    },
    signal?: AbortSignal
  ) => {
    const modeEndpointMap: Record<AnalysisMode, string> = {
      complete: '/api/analyze',
      errors: '/api/analyze',
      bugs: '/api/analyze/bugs',
      security: '/api/analyze/security',
      performance: '/api/analyze/performance',
      quality: '/api/analyze/quality',
      optimize: '/api/analyze/fix',
      fix: '/api/analyze/fix',
      explain: '/api/analyze/explain',
    };
    return request<AnalysisResponse>(modeEndpointMap[payload.mode] || '/api/analyze', {
      method: 'POST',
      body: JSON.stringify(payload),
      signal,
    });
  },

  analyzeStatic: (payload: { code: string; language?: string | null; filename?: string; mode?: AnalysisMode }) =>
    request<AnalysisResponse>('/api/analyze/static', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  fixCode: (payload: {
    code: string;
    language?: string | null;
    filename?: string;
    issues: CodeIssue[];
    target_issue_id?: string;
    instructions?: string;
  }) =>
    request<FixResponse>('/api/fix', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  verifyFix: (payload: {
    original_code: string;
    corrected_code: string;
    filename?: string;
    language?: string | null;
    original_issues?: CodeIssue[];
    use_ai?: boolean;
  }) =>
    request<VerificationResult>('/api/verify-fix', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  uploadFile: (file: File) => {
    const form = new FormData();
    form.append('file', file);
    return request<{
      filename: string;
      language: string;
      size_bytes: number;
      content: string;
      detection: DetectionInfo;
    }>('/api/upload', { method: 'POST', body: form });
  },

  uploadZip: (file: File) => {
    const form = new FormData();
    form.append('file', file);
    return request<ZipUploadResponse>('/api/upload/zip', { method: 'POST', body: form });
  },

  analyzeZip: (payload: { upload_id: string; files: string[]; mode: AnalysisMode; store_source_code?: boolean }) =>
    request<RepoAnalyzeResponse>('/api/upload/zip/analyze', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  deleteZipSession: (uploadId: string) =>
    request<{ deleted: boolean }>(`/api/upload/zip/${encodeURIComponent(uploadId)}`, { method: 'DELETE' }),

  inspectRepo: (url: string) =>
    request<RepoInspectResponse>('/api/repository/inspect', {
      method: 'POST',
      body: JSON.stringify({ url }),
    }),

  analyzeRepo: (payload: { url: string; files: string[]; mode: AnalysisMode; store_source_code?: boolean }) =>
    request<RepoAnalyzeResponse>('/api/repository/analyze', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  listHistory: (params?: { search?: string; language?: string; severity?: string }) => {
    const qs = new URLSearchParams();
    if (params?.search) qs.set('search', params.search);
    if (params?.language && params.language !== 'All') qs.set('language', params.language);
    if (params?.severity && params.severity !== 'All') qs.set('severity', params.severity);
    const suffix = qs.toString() ? `?${qs.toString()}` : '';
    return request<HistoryListResponse>(`/api/history${suffix}`);
  },

  getAnalysis: (id: string) => request<AnalysisResponse>(`/api/history/${encodeURIComponent(id)}`),

  deleteAnalysis: (id: string) =>
    request<{ deleted: boolean }>(`/api/history/${encodeURIComponent(id)}`, { method: 'DELETE' }),

  deleteSourceCode: (id: string) =>
    request<{ deleted_source: boolean }>(`/api/history/${encodeURIComponent(id)}/source`, { method: 'DELETE' }),

  deleteAllHistory: () =>
    request<{ deleted_all: boolean; deleted_count: number }>('/api/history?confirm=true', { method: 'DELETE' }),

  chat: (payload: {
    message: string;
    code?: string;
    language?: string;
    analysis_summary?: string;
    findings?: Array<Record<string, unknown>>;
    history?: ChatMessage[];
  }) =>
    request<{ reply: string; model: string; provider: string }>('/api/chat', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  startWebsiteScan: (url: string) =>
    request<{ scan_id: string; url: string; status: string; progress: number }>('/api/website/scan', {
      method: 'POST',
      body: JSON.stringify({ url }),
    }),

  getWebsiteScanStatus: (scanId: string) =>
    request<WebsiteScanSummary>(`/api/website/scan/${encodeURIComponent(scanId)}`, undefined, 15_000),

  getWebsiteScanResults: (scanId: string) =>
    request<WebsiteScanDetail>(`/api/website/results/${encodeURIComponent(scanId)}`, undefined, 20_000),

  listWebsiteHistory: () =>
    request<{ items: WebsiteScanSummary[]; total: number }>('/api/website/history', undefined, 20_000),

  deleteWebsiteScan: (scanId: string) =>
    request<{ deleted: boolean }>(`/api/website/scan/${encodeURIComponent(scanId)}`, { method: 'DELETE' }),

  fixWebsiteIssue: (payload: { url: string; finding: Record<string, unknown>; source_code?: string }) =>
    request<WebsiteFixResponse>('/api/website/fix', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  uploadProjectZip: (file: File) => {
    const form = new FormData();
    form.append('file', file);
    return request<ProjectUploadResponse>('/api/project/upload', { method: 'POST', body: form });
  },

  analyzeProjectFiles: (payload: { upload_id: string; files: string[]; include_ai: boolean }) =>
    request<{
      upload_id: string;
      files_analyzed: number;
      file_results: Array<{ file_path: string; language: string; result?: AnalysisResult; error?: string }>;
    }>('/api/project/analyze', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  fixProjectFile: (payload: { upload_id: string; file_path: string; instructions?: string }) =>
    request<ProjectFixResponse>('/api/project/fix', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  downloadRepairedProject: async (payload: {
    upload_id: string;
    patched_files: Record<string, string>;
  }): Promise<{ blob: Blob; filename: string }> => {
    const res = await fetch(`${API_BASE_URL}/api/project/download`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    if (!res.ok) {
      throw new ApiError(formatHttpError(res.status, '/api/project/download'), res.status);
    }
    const blob = await res.blob();
    const cd = res.headers.get('Content-Disposition') || '';
    const match = cd.match(/filename="([^"]+)"/);
    return { blob, filename: match?.[1] || 'project-fixed.zip' };
  },

  downloadReport: async (
    format: 'pdf' | 'json' | 'markdown',
    payload: {
      analysis_id?: string;
      result?: AnalysisResult;
      filename?: string;
      analysis_mode?: string;
      repository_url?: string | null;
    }
  ): Promise<{ blob: Blob; filename: string }> => {
    if (import.meta.env.PROD && !API_BASE_URL) {
      throw new ApiError(
        'Backend API URL is not configured. Set VITE_API_BASE_URL in Netlify environment variables and redeploy.',
        0
      );
    }
    const res = await fetch(`${API_BASE_URL}/api/reports/${format}`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    if (!res.ok) {
      let detail: string | undefined;
      if ((res.headers.get('content-type') || '').toLowerCase().includes('application/json')) {
        try {
          const err = await res.json();
          if (err?.detail) detail = String(err.detail);
        } catch {
          // ignore
        }
      }
      throw new ApiError(formatHttpError(res.status, `/api/reports/${format}`, detail), res.status);
    }
    const blob = await res.blob();
    const cd = res.headers.get('Content-Disposition') || '';
    const match = cd.match(/filename="([^"]+)"/);
    const ext = format === 'markdown' ? 'md' : format;
    const filename = match?.[1] || `codeguardian-report.${ext}`;
    return { blob, filename };
  },
};

export function triggerDownload(blob: Blob, filename: string) {
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}
