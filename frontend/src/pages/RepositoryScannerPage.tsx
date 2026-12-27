import {
  AlertCircle,
  Download,
  ExternalLink,
  FolderGit2,
  Loader2,
  Search,
  Star,
} from 'lucide-react';
import { useState } from 'react';
import { Link } from 'react-router-dom';
import { SeverityBadge, VerificationBadge } from '../components/SeverityBadge';
import { api, triggerDownload } from '../services/api';
import {
  ANALYSIS_MODES,
  type AnalysisMode,
  type RepoAnalyzeResponse,
  type RepoInspectResponse,
} from '../types/api';

export function RepositoryScannerPage() {
  const [url, setUrl] = useState('');
  const [mode, setMode] = useState<AnalysisMode>('complete');
  const [inspecting, setInspecting] = useState(false);
  const [analyzing, setAnalyzing] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [repo, setRepo] = useState<RepoInspectResponse | null>(null);
  const [selectedFiles, setSelectedFiles] = useState<string[]>([]);
  const [scanResult, setScanResult] = useState<RepoAnalyzeResponse | null>(null);

  const handleInspect = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!url.trim()) return;
    setInspecting(true);
    setError(null);
    setRepo(null);
    setScanResult(null);
    try {
      const data = await api.inspectRepo(url.trim());
      setRepo(data);
      setSelectedFiles(data.files.slice(0, 3).map((f) => f.path));
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to inspect GitHub repository.');
    } finally {
      setInspecting(false);
    }
  };

  const handleScan = async () => {
    if (!repo || selectedFiles.length === 0) return;
    setAnalyzing(true);
    setError(null);
    try {
      const res = await api.analyzeRepo({
        url: repo.html_url,
        files: selectedFiles,
        mode,
      });
      setScanResult(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Repository analysis failed.');
    } finally {
      setAnalyzing(false);
    }
  };

  const exportFileReport = async (analysisId: string, format: 'markdown' | 'json' | 'pdf') => {
    try {
      const { blob, filename } = await api.downloadReport(format, { analysis_id: analysisId });
      triggerDownload(blob, filename);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Report export failed.');
    }
  };

  return (
    <div className="space-y-6">
      <div className="cg-panel p-6">
        <div className="flex items-start gap-3">
          <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-sky-500/15 text-sky-400">
            <FolderGit2 className="h-5 w-5" />
          </div>
          <div>
            <h2 className="text-lg font-semibold text-white">Public GitHub Repository Scanner</h2>
            <p className="mt-1 text-xs text-slate-400">
              Inspect public GitHub repositories via the official GitHub REST API. Repository code is never executed,
              private repos are not accessed, and strict URL/size limits are enforced.
            </p>
          </div>
        </div>

        <form onSubmit={handleInspect} className="mt-5 flex flex-col gap-3 sm:flex-row">
          <input
            type="url"
            value={url}
            onChange={(e) => setUrl(e.target.value)}
            placeholder="https://github.com/owner/repository"
            className="cg-input flex-1"
            required
          />
          <button type="submit" disabled={inspecting} className="cg-btn-primary shrink-0">
            {inspecting ? <Loader2 className="h-4 w-4 animate-spin" /> : <Search className="h-4 w-4" />}
            {inspecting ? 'Fetching Tree...' : 'Inspect Repository'}
          </button>
        </form>

        {error && (
          <div className="mt-4 flex items-start gap-2 rounded-lg border border-red-500/35 bg-red-500/10 p-3 text-xs text-red-200">
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-red-400" />
            <span>{error}</span>
          </div>
        )}
      </div>

      {repo && (
        <div className="cg-panel space-y-4 p-6">
          <div className="flex flex-wrap items-start justify-between gap-4 border-b border-slate-800 pb-4">
            <div>
              <div className="flex items-center gap-2">
                <h3 className="text-base font-semibold text-white">{repo.full_name}</h3>
                <a
                  href={repo.html_url}
                  target="_blank"
                  rel="noreferrer"
                  className="text-sky-400 hover:text-sky-300"
                >
                  <ExternalLink className="h-4 w-4" />
                </a>
              </div>
              {repo.description && <p className="mt-1 text-xs text-slate-400">{repo.description}</p>}
              <div className="mt-2 flex flex-wrap gap-3 text-xs text-slate-400">
                <span className="inline-flex items-center gap-1">
                  <Star className="h-3.5 w-3.5 text-yellow-400" /> {repo.stars}
                </span>
                <span>Branch: {repo.default_branch}</span>
                {repo.language && <span>Primary: {repo.language}</span>}
                {repo.rate_limit_remaining !== null && (
                  <span>GitHub API remaining: {repo.rate_limit_remaining}</span>
                )}
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-2">
              <select
                value={mode}
                onChange={(e) => setMode(e.target.value as AnalysisMode)}
                className="cg-input w-auto text-xs"
              >
                {ANALYSIS_MODES.map((m) => (
                  <option key={m.value} value={m.value}>
                    {m.label}
                  </option>
                ))}
              </select>
              <button
                onClick={handleScan}
                disabled={analyzing || selectedFiles.length === 0}
                className="cg-btn-primary text-xs"
              >
                {analyzing ? <Loader2 className="h-4 w-4 animate-spin" /> : null}
                {analyzing ? 'Scanning...' : `Analyze ${selectedFiles.length} File(s)`}
              </button>
            </div>
          </div>

          <p className="text-xs text-slate-400">
            Showing {repo.files.length} supported source file(s)
            {repo.truncated ? ' (list capped by safety limit)' : ''}. Select up to 10 files to analyze:
          </p>

          <div className="grid max-h-72 gap-2 overflow-y-auto sm:grid-cols-2 lg:grid-cols-3">
            {repo.files.map((file) => {
              const checked = selectedFiles.includes(file.path);
              return (
                <label
                  key={file.path}
                  className={`flex cursor-pointer items-center gap-2 rounded-lg border px-3 py-2 text-xs transition ${
                    checked
                      ? 'border-sky-500/50 bg-sky-500/10 text-sky-100'
                      : 'border-slate-800 bg-navy-950/60 text-slate-300 hover:border-slate-700'
                  }`}
                >
                  <input
                    type="checkbox"
                    checked={checked}
                    onChange={(e) => {
                      if (e.target.checked) {
                        setSelectedFiles((prev) => [...prev, file.path].slice(0, 10));
                      } else {
                        setSelectedFiles((prev) => prev.filter((p) => p !== file.path));
                      }
                    }}
                  />
                  <span className="truncate font-mono">{file.path}</span>
                  <span className="ml-auto shrink-0 text-[10px] text-slate-500">{file.language}</span>
                </label>
              );
            })}
          </div>
        </div>
      )}

      {scanResult && (
        <div className="space-y-4">
          <div className="cg-panel p-5">
            <div className="flex flex-wrap items-center justify-between gap-4">
              <div>
                <h3 className="text-base font-semibold text-white">Repository Summary — {scanResult.full_name}</h3>
                <p className="mt-1 text-xs text-slate-400">{scanResult.summary}</p>
              </div>
              <div className="flex items-center gap-4">
                <div className="text-right">
                  <p className="text-[11px] uppercase text-slate-400">Avg Score</p>
                  <p className="text-xl font-bold text-white">{scanResult.average_quality_score ?? '—'}</p>
                </div>
                <SeverityBadge level={scanResult.risk_level} />
              </div>
            </div>
          </div>

          {scanResult.file_results.map((item) => {
            const allIssues = item.result
              ? [
                  ...item.result.bugs,
                  ...item.result.security_issues,
                  ...item.result.performance_issues,
                  ...item.result.quality_issues,
                ]
              : [];
            return (
              <div key={item.file_path} className="cg-panel p-5">
                <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-800 pb-3">
                  <div>
                    <p className="font-mono text-sm font-semibold text-white">{item.file_path}</p>
                    <p className="text-xs text-slate-400">{item.language}</p>
                  </div>
                  {item.result && item.analysis_id && (
                    <div className="flex flex-wrap items-center gap-2">
                      <SeverityBadge level={item.result.risk_level} />
                      <Link to={`/analyze?id=${item.analysis_id}`} className="cg-btn-secondary py-1 text-xs">
                        Open Details
                      </Link>
                      <button
                        onClick={() => exportFileReport(item.analysis_id!, 'markdown')}
                        className="cg-btn-secondary py-1 text-xs"
                      >
                        <Download className="h-3.5 w-3.5" /> MD
                      </button>
                    </div>
                  )}
                </div>

                {item.error ? (
                  <p className="mt-3 text-xs text-red-300">{item.error}</p>
                ) : allIssues.length === 0 ? (
                  <p className="mt-3 text-xs text-slate-400">No findings reported for this file.</p>
                ) : (
                  <div className="mt-3 space-y-2">
                    {allIssues.map((issue) => (
                      <div key={issue.id} className="rounded-lg border border-slate-800 bg-navy-950/60 p-3 text-xs">
                        <div className="flex flex-wrap items-center gap-2">
                          <SeverityBadge level={issue.severity} />
                          <VerificationBadge verification={issue.verification} />
                          {issue.line_number && (
                            <span className="font-mono text-sky-400">Line {issue.line_number}</span>
                          )}
                        </div>
                        <p className="mt-1.5 font-medium text-white">{issue.title}</p>
                        <p className="mt-0.5 text-slate-400">{issue.recommendation}</p>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
