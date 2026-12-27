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
  RepoAnalyzeResponse,
  RepoInspectResponse,
  VerificationResult,
  ZipUploadResponse,
} from '../types/api';

const BASE = (import.meta.env.VITE_API_BASE_URL || '').trim().replace(/\/+$/, '');

export class ApiError extends Error {
  status: number;
  constructor(message: string, status: number) {
    super(message);
    this.status = status;
  }
}

const DEFAULT_TIMEOUT_MS = 65_000;

async function request<T>(path: string, init?: RequestInit, timeoutMs = DEFAULT_TIMEOUT_MS): Promise<T> {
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

  try {
    const res = await fetch(`${BASE}${path}`, {
      ...init,
      signal: timeoutController.signal,
      headers: {
        ...(init?.body instanceof FormData ? {} : { 'Content-Type': 'application/json' }),
        ...(init?.headers || {}),
      },
    });

    if (!res.ok) {
      let detail = `Request failed (${res.status})`;
      try {
        const errBody = await res.json();
        if (errBody?.detail) detail = String(errBody.detail);
      } catch {
        detail = res.statusText || detail;
      }
      throw new ApiError(detail, res.status);
    }
    return (await res.json()) as T;
  } catch (err) {
    if (timedOut) {
      throw new ApiError(
        'Request timed out. If the backend is waking up from idle sleep, please retry in a moment.',
        408
      );
    }
    throw err;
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
      30_000
    ),
  limits: () => request<LimitsResponse>('/api/settings/limits', undefined, 20_000),
  dashboardStats: () => request<DashboardStats>('/api/dashboard/stats'),

  detectLanguage: (payload: { code: string; filename?: string; use_ai_fallback?: boolean }) =>
    request<DetectionInfo>('/api/detect-language', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  analyze: (payload: {
    code: string;
    language?: string | null;
    filename?: string;
    mode: AnalysisMode;
    description?: string;
    question?: string;
    store_source_code?: boolean;
  }, signal?: AbortSignal) => {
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
    const res = await fetch(`${BASE}/api/reports/${format}`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    if (!res.ok) {
      let detail = `Failed to export ${format.toUpperCase()} report (${res.status})`;
      try {
        const err = await res.json();
        if (err?.detail) detail = String(err.detail);
      } catch {
        // ignore
      }
      throw new ApiError(detail, res.status);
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
