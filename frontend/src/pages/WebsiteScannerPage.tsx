import {
  AlertCircle,
  CheckCircle2,
  Download,
  ExternalLink,
  FolderArchive,
  FolderGit2,
  Globe,
  Loader2,
  Search,
  Shield,
  Wrench,
  X,
} from 'lucide-react';
import { useEffect, useMemo, useRef, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { SeverityBadge } from '../components/SeverityBadge';
import { api, triggerDownload } from '../services/api';
import type {
  ProjectFixResponse,
  ProjectUploadResponse,
  WebsiteFinding,
  WebsiteFixResponse,
  WebsiteScanDetail,
} from '../types/api';

type SectionTab = 'Overview' | 'Errors' | 'Performance' | 'SEO' | 'Accessibility' | 'Security' | 'Recommendations';
const SECTION_TABS: SectionTab[] = ['Overview', 'Errors', 'Performance', 'SEO', 'Accessibility', 'Security', 'Recommendations'];
const SEVERITY_FILTERS = ['All', 'Critical', 'High', 'Medium', 'Low'] as const;

export function WebsiteScannerPage() {
  const [searchParams] = useSearchParams();
  const scanIdParam = searchParams.get('scan');

  const [urlInput, setUrlInput] = useState('');
  const [scanning, setScanning] = useState(false);
  const [scanDetail, setScanDetail] = useState<WebsiteScanDetail | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [activeTab, setActiveTab] = useState<SectionTab>('Overview');
  const [severityFilter, setSeverityFilter] = useState<string>('All');

  // AI Fix Modal
  const [fixingFinding, setFixingFinding] = useState<WebsiteFinding | null>(null);
  const [fixLoading, setFixLoading] = useState(false);
  const [fixError, setFixError] = useState<string | null>(null);
  const [fixResult, setFixResult] = useState<WebsiteFixResponse | null>(null);

  // Project ZIP repair drawer
  const [showProjectRepair, setShowProjectRepair] = useState(false);
  const [projectSession, setProjectSession] = useState<ProjectUploadResponse | null>(null);
  const [projectFileFix, setProjectFileFix] = useState<ProjectFixResponse | null>(null);
  const [patchedFiles, setPatchedFiles] = useState<Record<string, string>>({});
  const [projectBusy, setProjectBusy] = useState(false);
  const [projectError, setProjectError] = useState<string | null>(null);

  const pollTimerRef = useRef<number | null>(null);
  const projectInputRef = useRef<HTMLInputElement>(null);

  const stopPolling = () => {
    if (pollTimerRef.current) {
      window.clearInterval(pollTimerRef.current);
      pollTimerRef.current = null;
    }
  };

  useEffect(() => {
    return () => stopPolling();
  }, []);

  const loadScanResults = async (id: string) => {
    try {
      const detail = await api.getWebsiteScanResults(id);
      setScanDetail(detail);
      setUrlInput(detail.url);
      if (detail.status === 'completed' || detail.status === 'failed') {
        setScanning(false);
        stopPolling();
        if (detail.status === 'failed' && detail.error_message) {
          setError(detail.error_message);
        }
      }
    } catch (err) {
      stopPolling();
      setScanning(false);
      setError(err instanceof Error ? err.message : 'Unable to load website scan.');
    }
  };

  useEffect(() => {
    if (!scanIdParam) return;
    loadScanResults(scanIdParam);
  }, [scanIdParam]);

  const startPolling = (scanId: string) => {
    stopPolling();
    pollTimerRef.current = window.setInterval(() => {
      loadScanResults(scanId);
    }, 1500);
  };

  const handleScan = async (e: React.FormEvent) => {
    e.preventDefault();
    const target = urlInput.trim();
    if (!target) {
      setError('Enter a public website URL to scan (e.g. https://example.com).');
      return;
    }
    setError(null);
    setScanDetail(null);
    setActiveTab('Overview');
    setSeverityFilter('All');
    setScanning(true);

    try {
      const started = await api.startWebsiteScan(target);
      setScanDetail({
        id: started.scan_id,
        url: started.url,
        status: 'queued',
        progress: started.progress,
        current_step: 'Queued for scanning...',
        pages_scanned: 0,
        response_time_ms: 0,
        total_findings: 0,
        critical_count: 0,
        high_count: 0,
        medium_count: 0,
        low_count: 0,
        info_count: 0,
        created_at: new Date().toISOString(),
        results: null,
      });
      startPolling(started.scan_id);
    } catch (err) {
      setScanning(false);
      setError(err instanceof Error ? err.message : 'Failed to start website scan.');
    }
  };

  const handleFixFinding = async (finding: WebsiteFinding) => {
    if (!scanDetail) return;
    setFixingFinding(finding);
    setFixLoading(true);
    setFixError(null);
    setFixResult(null);
    try {
      const res = await api.fixWebsiteIssue({ url: scanDetail.url, finding: finding as unknown as Record<string, unknown> });
      setFixResult(res);
    } catch (err) {
      setFixError(err instanceof Error ? err.message : 'AI fix generation failed.');
    } finally {
      setFixLoading(false);
    }
  };

  const handleProjectZipUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    e.target.value = '';
    if (!file) return;
    setProjectBusy(true);
    setProjectError(null);
    setProjectFileFix(null);
    setPatchedFiles({});
    try {
      const uploaded = await api.uploadProjectZip(file);
      setProjectSession(uploaded);
    } catch (err) {
      setProjectError(err instanceof Error ? err.message : 'Failed to upload project ZIP.');
    } finally {
      setProjectBusy(false);
    }
  };

  const handleFixProjectFile = async (filePath: string) => {
    if (!projectSession) return;
    setProjectBusy(true);
    setProjectError(null);
    setProjectFileFix(null);
    try {
      const res = await api.fixProjectFile({ upload_id: projectSession.upload_id, file_path: filePath });
      setProjectFileFix(res);
      if (res.ai_error) setProjectError(res.ai_error);
    } catch (err) {
      setProjectError(err instanceof Error ? err.message : 'Project file fix failed.');
    } finally {
      setProjectBusy(false);
    }
  };

  const handleDownloadPatchedZip = async () => {
    if (!projectSession) return;
    setProjectBusy(true);
    try {
      const { blob, filename } = await api.downloadRepairedProject({
        upload_id: projectSession.upload_id,
        patched_files: patchedFiles,
      });
      triggerDownload(blob, filename);
    } catch (err) {
      setProjectError(err instanceof Error ? err.message : 'Failed to download repaired project.');
    } finally {
      setProjectBusy(false);
    }
  };

  const findings = scanDetail?.results?.findings || [];
  const filteredFindings = useMemo(() => {
    return findings.filter((f) => {
      const catMatch =
        activeTab === 'Overview' || activeTab === 'Recommendations'
          ? true
          : f.category.toLowerCase() === activeTab.toLowerCase();
      const sevMatch = severityFilter === 'All' || f.severity === severityFilter;
      return catMatch && sevMatch;
    });
  }, [findings, activeTab, severityFilter]);

  const categoryCount = (tab: SectionTab) => {
    if (tab === 'Overview' || tab === 'Recommendations') return findings.length;
    return findings.filter((f) => f.category.toLowerCase() === tab.toLowerCase()).length;
  };

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      {/* Hero URL Scanner Card */}
      <section className="cg-panel p-6">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="flex items-start gap-3">
            <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-blue-600/15 text-blue-400">
              <Globe className="h-5 w-5" />
            </div>
            <div>
              <h1 className="text-lg font-semibold text-white">Website Scanner</h1>
              <p className="mt-0.5 text-sm text-slate-400">
                Passive OWASP-aligned availability, performance, SEO, accessibility, and security audit for public websites.
              </p>
            </div>
          </div>

          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              onClick={() => setShowProjectRepair((s) => !s)}
              className="cg-btn-secondary text-xs"
            >
              <FolderArchive className="h-3.5 w-3.5" />
              Repair Project ZIP
            </button>
            <Link to="/repository" className="cg-btn-secondary text-xs">
              <FolderGit2 className="h-3.5 w-3.5" />
              GitHub Repo
            </Link>
          </div>
        </div>

        <form onSubmit={handleScan} className="mt-5 flex flex-col gap-3 sm:flex-row">
          <input
            type="text"
            value={urlInput}
            onChange={(e) => setUrlInput(e.target.value)}
            placeholder="https://example.com"
            className="cg-input flex-1 py-2.5 text-sm"
            aria-label="Website URL"
          />
          <button type="submit" disabled={scanning} className="cg-btn-primary shrink-0 px-6 py-2.5 text-sm font-semibold">
            {scanning ? <Loader2 className="h-4 w-4 animate-spin" /> : <Search className="h-4 w-4" />}
            {scanning ? 'Scanning...' : 'SCAN WEBSITE'}
          </button>
        </form>

        <p className="mt-2.5 text-[11px] text-slate-500">
          Passive read-only scanning only. Private IPs, localhost, and cloud metadata endpoints are blocked.
        </p>

        {error && (
          <div className="mt-4 flex items-start gap-2 rounded-md border border-red-500/35 bg-red-500/10 p-3 text-xs text-red-200">
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-red-400" />
            <span>{error}</span>
          </div>
        )}

        {scanning && scanDetail && (
          <div className="mt-4 space-y-2 rounded-md border border-slate-800 bg-[#0d131d] p-4">
            <div className="flex items-center justify-between text-xs">
              <span className="font-medium text-blue-300">{scanDetail.current_step}</span>
              <span className="font-mono text-slate-400">{scanDetail.progress}%</span>
            </div>
            <div className="h-2 w-full overflow-hidden rounded-full bg-slate-800">
              <div
                className="h-full rounded-full bg-blue-500 transition-all duration-300"
                style={{ width: `${scanDetail.progress}%` }}
              />
            </div>
          </div>
        )}
      </section>

      {/* Optional Project ZIP Repair Section */}
      {showProjectRepair && (
        <section className="cg-panel space-y-4 p-5">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h2 className="text-sm font-semibold text-white">Repair Website Project (ZIP)</h2>
              <p className="text-xs text-slate-400">
                Upload your source ZIP to detect frameworks, fix files with Gemini, validate syntax, and download the repaired ZIP.
              </p>
            </div>
            <div className="flex gap-2">
              <input ref={projectInputRef} type="file" accept=".zip" onChange={handleProjectZipUpload} className="hidden" />
              <button
                type="button"
                onClick={() => projectInputRef.current?.click()}
                disabled={projectBusy}
                className="cg-btn-primary text-xs"
              >
                {projectBusy ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <FolderArchive className="h-3.5 w-3.5" />}
                Upload Project ZIP
              </button>
              {projectSession && Object.keys(patchedFiles).length > 0 && (
                <button type="button" onClick={handleDownloadPatchedZip} disabled={projectBusy} className="cg-btn-secondary text-xs">
                  <Download className="h-3.5 w-3.5" />
                  Download Fixed ZIP ({Object.keys(patchedFiles).length})
                </button>
              )}
            </div>
          </div>

          <p className="text-[11px] text-slate-500">
            Note: Remote websites cannot be edited from a URL-only scan. Write/commit access to private GitHub repos requires OAuth App setup; public GitHub repos can be scanned under{' '}
            <Link to="/repository" className="text-blue-400 hover:underline">Repository Scanner</Link>.
          </p>

          {projectError && (
            <div className="rounded-md border border-amber-500/30 bg-amber-500/10 p-3 text-xs text-amber-200">{projectError}</div>
          )}

          {projectSession && (
            <div className="space-y-3">
              <div className="flex flex-wrap items-center gap-2 text-xs text-slate-300">
                <span className="font-medium text-white">{projectSession.archive_name}</span>
                <span className="text-slate-500">• {projectSession.files.length} source files</span>
                {projectSession.frameworks.map((fw) => (
                  <span key={fw} className="rounded bg-blue-600/15 px-2 py-0.5 text-[11px] text-blue-300">{fw}</span>
                ))}
              </div>
              <div className="grid max-h-52 gap-2 overflow-y-auto sm:grid-cols-2 lg:grid-cols-3">
                {projectSession.files.slice(0, 30).map((f) => (
                  <div key={f.path} className="flex items-center justify-between gap-2 rounded border border-slate-800 bg-[#0d131d] px-2.5 py-1.5 text-xs">
                    <span className="truncate font-mono text-slate-200">{f.path}</span>
                    <button
                      type="button"
                      onClick={() => handleFixProjectFile(f.path)}
                      disabled={projectBusy}
                      className="shrink-0 text-[11px] font-medium text-blue-400 hover:underline disabled:opacity-50"
                    >
                      {patchedFiles[f.path] ? 'Fixed ✓' : 'AI Fix'}
                    </button>
                  </div>
                ))}
              </div>
            </div>
          )}

          {projectFileFix?.corrected_code && (
            <div className="space-y-2 rounded-md border border-slate-700 bg-[#0d131d] p-4 text-xs">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="font-mono font-semibold text-white">{projectFileFix.file_path}</span>
                <span className="rounded bg-slate-800 px-2 py-0.5 text-[11px] text-slate-200">
                  {projectFileFix.validation_status}
                </span>
              </div>
              {projectFileFix.validation_summary && <p className="text-slate-400">{projectFileFix.validation_summary}</p>}
              <pre className="max-h-52 overflow-auto rounded border border-slate-800 bg-[#090d14] p-3 font-mono text-xs text-slate-100">
                <code>{projectFileFix.corrected_code}</code>
              </pre>
              <button
                type="button"
                onClick={() => {
                  setPatchedFiles((prev) => ({ ...prev, [projectFileFix.file_path]: projectFileFix.corrected_code! }));
                }}
                className="cg-btn-primary text-xs"
              >
                Include in Fixed ZIP
              </button>
            </div>
          )}
        </section>
      )}

      {/* Results Dashboard */}
      {scanDetail?.status === 'completed' && scanDetail.results && (
        <div className="space-y-5">
          {/* Summary Strip */}
          <div className="cg-panel flex flex-wrap items-center justify-between gap-4 p-5">
            <div className="min-w-0">
              <div className="flex items-center gap-2">
                <a
                  href={scanDetail.url}
                  target="_blank"
                  rel="noreferrer"
                  className="truncate text-base font-semibold text-white hover:text-blue-400"
                >
                  {scanDetail.url}
                </a>
                <ExternalLink className="h-3.5 w-3.5 shrink-0 text-slate-500" />
              </div>
              <p className="mt-1 text-xs text-slate-400">
                Status: <span className="text-emerald-400">Completed</span> • {scanDetail.pages_scanned} page(s) scanned •{' '}
                {scanDetail.response_time_ms} ms initial response
                {scanDetail.results.tls?.days_remaining !== undefined
                  ? ` • TLS valid (${scanDetail.results.tls.days_remaining}d left)`
                  : ''}
              </p>
            </div>

            <div className="flex flex-wrap gap-3 text-center text-xs">
              <div className="rounded-md border border-red-500/30 bg-red-500/10 px-3 py-1.5">
                <span className="block text-lg font-bold leading-none text-red-300">{scanDetail.critical_count}</span>
                <span className="text-[10px] text-red-200/80">Critical</span>
              </div>
              <div className="rounded-md border border-orange-500/30 bg-orange-500/10 px-3 py-1.5">
                <span className="block text-lg font-bold leading-none text-orange-300">{scanDetail.high_count}</span>
                <span className="text-[10px] text-orange-200/80">High</span>
              </div>
              <div className="rounded-md border border-yellow-500/30 bg-yellow-500/10 px-3 py-1.5">
                <span className="block text-lg font-bold leading-none text-yellow-200">{scanDetail.medium_count}</span>
                <span className="text-[10px] text-yellow-100/80">Medium</span>
              </div>
              <div className="rounded-md border border-blue-500/30 bg-blue-500/10 px-3 py-1.5">
                <span className="block text-lg font-bold leading-none text-blue-300">{scanDetail.low_count}</span>
                <span className="text-[10px] text-blue-200/80">Low</span>
              </div>
            </div>
          </div>

          {/* Section Tabs + Severity Filter */}
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex gap-1 overflow-x-auto">
              {SECTION_TABS.map((tab) => {
                const active = activeTab === tab;
                const count = tab === 'Overview' || tab === 'Recommendations' ? undefined : categoryCount(tab);
                return (
                  <button
                    key={tab}
                    type="button"
                    onClick={() => setActiveTab(tab)}
                    className={`inline-flex shrink-0 items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-medium transition-colors ${
                      active ? 'bg-blue-600/20 text-blue-300' : 'text-slate-400 hover:bg-slate-800/70 hover:text-slate-200'
                    }`}
                  >
                    {tab}
                    {typeof count === 'number' && (
                      <span className="rounded bg-slate-800 px-1.5 text-[10px] text-slate-300">{count}</span>
                    )}
                  </button>
                );
              })}
            </div>

            <select
              value={severityFilter}
              onChange={(e) => setSeverityFilter(e.target.value)}
              className="cg-input w-auto text-xs"
              aria-label="Filter by severity"
            >
              {SEVERITY_FILTERS.map((s) => (
                <option key={s} value={s}>
                  {s === 'All' ? 'All Severities' : s}
                </option>
              ))}
            </select>
          </div>

          {/* Overview Checks Transparency */}
          {activeTab === 'Overview' && (
            <div className="grid gap-4 md:grid-cols-2">
              <div className="cg-panel p-4">
                <h3 className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-emerald-400">
                  <CheckCircle2 className="h-3.5 w-3.5" /> Checks Performed
                </h3>
                <ul className="mt-2.5 space-y-1 text-xs text-slate-300">
                  {scanDetail.results.checks_performed.map((c, i) => (
                    <li key={i}>• {c}</li>
                  ))}
                </ul>
              </div>
              <div className="cg-panel p-4">
                <h3 className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-slate-400">
                  <Shield className="h-3.5 w-3.5" /> Not Measured (Honest Scope)
                </h3>
                <ul className="mt-2.5 space-y-1 text-xs text-slate-400">
                  {scanDetail.results.checks_not_performed.map((c, i) => (
                    <li key={i}>• {c}</li>
                  ))}
                </ul>
              </div>
            </div>
          )}

          {/* Findings List */}
          {filteredFindings.length === 0 ? (
            <div className="cg-panel py-10 text-center text-xs text-slate-400">
              No findings match the selected category and severity filter.
            </div>
          ) : (
            <div className="space-y-3">
              {filteredFindings.map((f) => (
                <div key={`${f.id}-${f.affected_url}`} className="cg-panel p-4">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex flex-wrap items-center gap-2">
                      <SeverityBadge level={f.severity} />
                      <span className="rounded bg-slate-800 px-2 py-0.5 text-[11px] text-slate-300">{f.category}</span>
                    </div>
                    <button
                      type="button"
                      onClick={() => handleFixFinding(f)}
                      className="inline-flex items-center gap-1 rounded border border-blue-500/40 bg-blue-600/15 px-2.5 py-1 text-xs font-medium text-blue-300 hover:bg-blue-600/25"
                    >
                      <Wrench className="h-3 w-3" />
                      AI Fix
                    </button>
                  </div>

                  <h4 className="mt-2 text-sm font-semibold text-white">{f.title}</h4>
                  <p className="mt-1 text-xs text-slate-400">{f.description}</p>
                  <p className="mt-1.5 font-mono text-[11px] text-slate-500 break-all">
                    URL: {f.affected_url} • Evidence: {f.evidence}
                  </p>
                  <p className="mt-2 rounded bg-[#0d131d] px-3 py-2 text-xs text-slate-200">
                    <span className="font-medium text-blue-400">Recommended solution: </span>
                    {f.recommendation}
                  </p>
                </div>
              ))}
            </div>
          )}

          <p className="text-[11px] text-slate-500">{scanDetail.results.disclaimer}</p>
        </div>
      )}

      {/* AI Fix Modal */}
      {fixingFinding && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 p-4">
          <div className="cg-panel flex max-h-[85vh] w-full max-w-2xl flex-col overflow-hidden bg-[#111722]">
            <div className="flex items-center justify-between border-b border-slate-800 px-5 py-3.5">
              <div>
                <h3 className="text-sm font-semibold text-white">AI Remediation — {fixingFinding.title}</h3>
                <p className="text-[11px] text-slate-400">{fixingFinding.affected_url}</p>
              </div>
              <button
                type="button"
                onClick={() => setFixingFinding(null)}
                className="rounded p-1 text-slate-400 hover:bg-slate-800 hover:text-white"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
            <div className="flex-1 space-y-3 overflow-y-auto p-5 text-xs">
              {fixLoading ? (
                <div className="flex items-center justify-center gap-2 py-10 text-slate-400">
                  <Loader2 className="h-4 w-4 animate-spin text-blue-400" />
                  Generating remediation with Gemini AI...
                </div>
              ) : fixError ? (
                <div className="rounded-md border border-red-500/30 bg-red-500/10 p-3 text-red-200">{fixError}</div>
              ) : fixResult ? (
                <>
                  <p className="leading-relaxed text-slate-200">{fixResult.explanation}</p>
                  {fixResult.affected_files.length > 0 && (
                    <div>
                      <p className="mb-1 font-semibold text-blue-400">Files to update:</p>
                      <div className="flex flex-wrap gap-1.5">
                        {fixResult.affected_files.map((af) => (
                          <span key={af} className="rounded bg-slate-800 px-2 py-0.5 font-mono text-slate-200">{af}</span>
                        ))}
                      </div>
                    </div>
                  )}
                  {fixResult.steps.length > 0 && (
                    <ol className="list-inside list-decimal space-y-1 text-slate-300">
                      {fixResult.steps.map((s, i) => (
                        <li key={i}>{s}</li>
                      ))}
                    </ol>
                  )}
                  {fixResult.example_fix && (
                    <pre className="overflow-auto rounded-md border border-slate-800 bg-[#090d14] p-3 font-mono text-xs text-slate-100">
                      <code>{fixResult.example_fix}</code>
                    </pre>
                  )}
                  <p className="rounded bg-slate-800/60 p-2.5 text-[11px] text-slate-400">{fixResult.note}</p>
                </>
              ) : null}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
