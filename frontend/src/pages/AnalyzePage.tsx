import {
  AlertCircle,
  Bot,
  ChevronDown,
  ChevronUp,
  Loader2,
  Play,
  Trash2,
  Upload,
  Wrench,
} from 'lucide-react';
import { useCallback, useEffect, useRef, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { AIChatDrawer } from '../components/AIChatDrawer';
import { CodeDiffModal } from '../components/CodeDiffModal';
import { ResultsPanel } from '../components/ResultsPanel';
import { StableCodeEditor, type StableCodeEditorHandle } from '../components/StableCodeEditor';
import { useAppStatus } from '../hooks/useAppStatus';
import { api, triggerDownload } from '../services/api';
import {
  ANALYSIS_MODES,
  LANGUAGE_EXT_MAP,
  type AnalysisMode,
  type AnalysisResponse,
  type CodeIssue,
  type VerificationResult,
  type ZipUploadResponse,
} from '../types/api';
import { detectLanguageLocally, type LocalDetection } from '../utils/localDetect';

export function AnalyzePage({ defaultMode = 'complete' }: { defaultMode?: AnalysisMode }) {
  const { aiStatus, storeSourceDefault } = useAppStatus();
  const [searchParams] = useSearchParams();
  const analysisIdParam = searchParams.get('id');

  // Uncontrolled editor ref — NO React state updates on every keystroke!
  const editorRef = useRef<StableCodeEditorHandle>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const detectTimerRef = useRef<number | null>(null);
  const requestIdRef = useRef(0);
  const abortRef = useRef<AbortController | null>(null);

  const [filename, setFilename] = useState('');
  const [localDet, setLocalDet] = useState<LocalDetection | null>(null);
  const [advancedOpen, setAdvancedOpen] = useState(false);
  const [mode, setMode] = useState<AnalysisMode>(defaultMode);
  const [description, setDescription] = useState('');
  const [storeSource, setStoreSource] = useState(storeSourceDefault);

  const [loading, setLoading] = useState(false);
  const [fixing, setFixing] = useState(false);
  const [verifying, setVerifying] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [analysis, setAnalysis] = useState<AnalysisResponse | null>(null);
  const [verification, setVerification] = useState<VerificationResult | null>(null);
  const [diffOpen, setDiffOpen] = useState(false);
  const [chatOpen, setChatOpen] = useState(false);
  const [diffOriginal, setDiffOriginal] = useState('');

  // ZIP state (only appears when user uploads a .zip)
  const [zipSession, setZipSession] = useState<ZipUploadResponse | null>(null);
  const [zipSelected, setZipSelected] = useState<string[]>([]);
  const [zipSummary, setZipSummary] = useState<string | null>(null);

  // Sync default mode when navigating directly to /optimizer
  useEffect(() => {
    setMode(defaultMode);
  }, [defaultMode]);

  // Cleanup pending timers and requests on unmount
  useEffect(() => {
    return () => {
      if (detectTimerRef.current) window.clearTimeout(detectTimerRef.current);
      abortRef.current?.abort();
    };
  }, []);

  // Load saved analysis when opened from History
  useEffect(() => {
    if (!analysisIdParam) return;
    setLoading(true);
    api
      .getAnalysis(analysisIdParam)
      .then((loaded) => {
        setAnalysis(loaded);
        setFilename(loaded.filename);
        setMode(loaded.analysis_mode);
        if (loaded.source_code) {
          editorRef.current?.setValue(loaded.source_code, false);
          const det = detectLanguageLocally(loaded.source_code, loaded.filename);
          if (det) {
            setLocalDet(det);
            editorRef.current?.setLanguage(det.monacoLanguage);
          }
        }
        const allIssues = [
          ...(loaded.result.syntax_errors || []),
          ...loaded.result.bugs,
          ...loaded.result.security_issues,
          ...loaded.result.performance_issues,
          ...loaded.result.quality_issues,
        ];
        editorRef.current?.applyIssues(allIssues);
        setError(null);
      })
      .catch((err) => setError(err instanceof Error ? err.message : 'Unable to load analysis.'))
      .finally(() => setLoading(false));
  }, [analysisIdParam]);

  // Lightweight local-only debounced language detection — ZERO API/AI calls while typing!
  const handleContentChange = useCallback((text: string) => {
    if (detectTimerRef.current) window.clearTimeout(detectTimerRef.current);
    detectTimerRef.current = window.setTimeout(() => {
      const det = detectLanguageLocally(text, filename || undefined);
      setLocalDet((prev) => {
        if (
          prev?.language === det?.language &&
          prev?.recognized === det?.recognized &&
          prev?.monacoLanguage === det?.monacoLanguage
        ) {
          return prev;
        }
        return det;
      });
      if (det?.monacoLanguage) {
        editorRef.current?.setLanguage(det.monacoLanguage);
      }
    }, 350);
  }, [filename]);

  const applyMarkers = useCallback((res: AnalysisResponse) => {
    const allIssues = [
      ...(res.result.syntax_errors || []),
      ...res.result.bugs,
      ...res.result.security_issues,
      ...res.result.performance_issues,
      ...res.result.quality_issues,
    ];
    editorRef.current?.applyIssues(allIssues);
    if (res.result.detection?.monaco_language) {
      editorRef.current?.setLanguage(res.result.detection.monaco_language);
    }
  }, []);

  const runAnalysis = useCallback(
    async (runMode: AnalysisMode) => {
      const currentCode = editorRef.current?.getValue() ?? '';
      if (!currentCode.trim()) {
        setError('Paste your code or upload a file before analyzing.');
        return;
      }

      abortRef.current?.abort();
      const controller = new AbortController();
      abortRef.current = controller;
      const myRequestId = ++requestIdRef.current;

      setLoading(true);
      setError(null);
      setZipSummary(null);
      setVerification(null);

      try {
        const res = await api.analyze(
          {
            code: currentCode,
            filename: filename.trim() || undefined,
            mode: runMode,
            description: description.trim() || undefined,
            store_source_code: storeSource,
          },
          controller.signal
        );
        // Ignore stale response if user started a newer request
        if (myRequestId !== requestIdRef.current) return;

        setAnalysis(res);
        // Only apply line markers if the user hasn't edited the code while the request was in flight
        if ((editorRef.current?.getValue() ?? '') === currentCode) {
          applyMarkers(res);
        }
      } catch (err) {
        if ((err as Error)?.name === 'AbortError') return;
        if (myRequestId !== requestIdRef.current) return;
        setError(err instanceof Error ? err.message : 'Analysis failed.');
      } finally {
        if (myRequestId === requestIdRef.current) setLoading(false);
      }
    },
    [filename, description, storeSource, applyMarkers]
  );

  const collectAllIssues = useCallback((): CodeIssue[] => {
    if (!analysis) return [];
    return [
      ...(analysis.result.syntax_errors || []),
      ...analysis.result.bugs,
      ...analysis.result.security_issues,
      ...analysis.result.performance_issues,
      ...analysis.result.quality_issues,
    ];
  }, [analysis]);

  const handleFix = useCallback(
    async (targetIssue?: CodeIssue) => {
      const currentCode = editorRef.current?.getValue() ?? '';
      if (!currentCode.trim()) return;
      setFixing(true);
      setError(null);
      try {
        const fixRes = await api.fixCode({
          code: currentCode,
          language: analysis?.language !== 'Unknown' ? analysis?.language : localDet?.language,
          filename: filename.trim() || undefined,
          issues: collectAllIssues(),
          target_issue_id: targetIssue?.id,
        });
        if (fixRes.ai_status !== 'completed' || !fixRes.corrected_code) {
          setError(fixRes.ai_error || 'Configure GEMINI_API_KEY in backend/.env to generate fixes.');
          return;
        }
        setDiffOriginal(currentCode);
        if (analysis) {
          setAnalysis({
            ...analysis,
            result: {
              ...analysis.result,
              corrected_code: fixRes.corrected_code,
              change_summary: fixRes.change_summary,
            },
          });
        }
        setDiffOpen(true);
      } catch (err) {
        setError(err instanceof Error ? err.message : 'Failed to generate fix.');
      } finally {
        setFixing(false);
      }
    },
    [analysis, localDet, filename, collectAllIssues]
  );

  const handleVerifyFix = useCallback(async () => {
    const corrected = analysis?.result.corrected_code;
    if (!corrected) return;
    const original = editorRef.current?.getValue() ?? '';
    setVerifying(true);
    setError(null);
    try {
      const ver = await api.verifyFix({
        original_code: original,
        corrected_code: corrected,
        filename: filename.trim() || undefined,
        language: analysis?.language !== 'Unknown' ? analysis?.language : undefined,
        original_issues: collectAllIssues(),
        use_ai: Boolean(aiStatus?.configured),
      });
      setVerification(ver);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Verification failed.');
    } finally {
      setVerifying(false);
    }
  }, [analysis, filename, collectAllIssues, aiStatus?.configured]);

  const handleUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    e.target.value = '';
    if (!file) return;
    setError(null);

    if (file.name.toLowerCase().endsWith('.zip')) {
      setLoading(true);
      try {
        const res = await api.uploadZip(file);
        setZipSession(res);
        setZipSelected(res.files.slice(0, 5).map((f) => f.path));
      } catch (err) {
        setError(err instanceof Error ? err.message : 'ZIP upload failed.');
      } finally {
        setLoading(false);
      }
      return;
    }

    try {
      const uploaded = await api.uploadFile(file);
      setFilename(uploaded.filename);
      editorRef.current?.setValue(uploaded.content, true);
      editorRef.current?.setLanguage(uploaded.detection.monaco_language);
      setLocalDet({
        language: uploaded.detection.language,
        monacoLanguage: uploaded.detection.monaco_language,
        confidence: uploaded.detection.confidence,
        mixed: uploaded.detection.mixed_languages,
        recognized: uploaded.detection.recognized,
      });
      setAnalysis(null);
      setVerification(null);
      editorRef.current?.clearIssues();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'File upload failed.');
    }
  };

  const handleAnalyzeZip = async () => {
    if (!zipSession || zipSelected.length === 0) return;
    setLoading(true);
    setError(null);
    try {
      const res = await api.analyzeZip({
        upload_id: zipSession.upload_id,
        files: zipSelected,
        mode,
        store_source_code: storeSource,
      });
      setZipSummary(res.summary);
      setZipSession(null);
      const firstOk = res.file_results.find((f) => f.result && f.analysis_id);
      if (firstOk && firstOk.result && firstOk.analysis_id) {
        setAnalysis({
          id: firstOk.analysis_id,
          filename: firstOk.file_path,
          language: firstOk.language,
          analysis_mode: mode,
          source_type: 'zip',
          created_at: new Date().toISOString(),
          source_stored: storeSource,
          result: firstOk.result,
        });
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'ZIP analysis failed.');
    } finally {
      setLoading(false);
    }
  };

  const handleClear = useCallback(() => {
    editorRef.current?.clear();
    setFilename('');
    setLocalDet(null);
    setAnalysis(null);
    setVerification(null);
    setError(null);
    setZipSummary(null);
  }, []);

  const handleJumpToLine = useCallback((line: number) => {
    editorRef.current?.revealLine(line);
  }, []);

  const handleOpenDiff = useCallback(() => {
    setDiffOriginal(editorRef.current?.getValue() ?? '');
    setDiffOpen(true);
  }, []);

  const handleApplyCode = useCallback((fixed: string) => {
    editorRef.current?.setValue(fixed, true);
    editorRef.current?.clearIssues();
  }, []);

  const displayedLanguage = analysis?.result.detection?.recognized
    ? analysis.result.detection.language
    : localDet?.recognized
      ? localDet.language
      : null;

  const displayedConfidence = analysis?.result.detection?.recognized
    ? analysis.result.detection.confidence
    : localDet?.recognized && localDet.confidence >= 60
      ? localDet.confidence
      : null;

  const handleDownloadCorrected = useCallback(() => {
    if (!analysis?.result.corrected_code) return;
    const ext = (displayedLanguage && LANGUAGE_EXT_MAP[displayedLanguage]) || '.txt';
    const base = filename.trim() || `code${ext}`;
    const fixedName = base.includes('.') ? base.replace(/(\.[^.]+)$/, '.fixed$1') : `${base}.fixed`;
    triggerDownload(new Blob([analysis.result.corrected_code], { type: 'text/plain;charset=utf-8' }), fixedName);
  }, [analysis, displayedLanguage, filename]);

  const handleExportReport = useCallback(
    async (format: 'pdf' | 'markdown' | 'json') => {
      if (!analysis) return;
      try {
        const { blob, filename: reportName } = await api.downloadReport(format, {
          analysis_id: analysis.id,
        });
        triggerDownload(blob, reportName);
      } catch (err) {
        setError(err instanceof Error ? err.message : `Failed to export ${format.toUpperCase()}.`);
      }
    },
    [analysis]
  );

  const showResults = Boolean(analysis || loading);

  return (
    <div className="mx-auto flex max-w-[1600px] flex-col gap-3">
      {/* Compact Top Heading */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <p className="text-sm text-slate-400">Find errors. Fix code. Build better software.</p>
        </div>

        {/* Fixed-height toolbar prevents layout shift while typing */}
        <div className="flex flex-wrap items-center gap-2">
          <div className="flex h-8 min-w-[120px] items-center justify-center rounded-md border border-slate-800 bg-[#111722] px-2.5 text-xs text-slate-300">
            {displayedLanguage ? (
              <span className="truncate font-medium">
                {displayedLanguage}
                {displayedConfidence ? (
                  <span className="ml-1.5 text-slate-500">{displayedConfidence}%</span>
                ) : null}
              </span>
            ) : (
              <span className="text-slate-500">Auto-detect</span>
            )}
          </div>

          <input ref={fileInputRef} type="file" onChange={handleUpload} className="hidden" />
          <button
            type="button"
            onClick={() => fileInputRef.current?.click()}
            className="cg-btn-secondary h-8 text-xs"
          >
            <Upload className="h-3.5 w-3.5" />
            Upload File
          </button>
          <button type="button" onClick={handleClear} className="cg-btn-secondary h-8 text-xs">
            <Trash2 className="h-3.5 w-3.5" />
            Clear
          </button>

          <button
            type="button"
            onClick={() => runAnalysis(mode)}
            disabled={loading}
            className="cg-btn-primary h-8 text-xs"
          >
            {loading ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Play className="h-3.5 w-3.5" />}
            Analyze Code
          </button>
          <button
            type="button"
            onClick={() => runAnalysis('fix')}
            disabled={loading}
            className="cg-btn-secondary h-8 border-blue-500/40 text-xs text-blue-300 hover:bg-blue-600/15"
          >
            <Wrench className="h-3.5 w-3.5" />
            Analyze &amp; Fix
          </button>

          <button
            type="button"
            onClick={() => setAdvancedOpen((o) => !o)}
            className="inline-flex h-8 items-center gap-1 rounded-md px-2 text-xs text-slate-400 hover:bg-slate-800/70 hover:text-slate-200"
            aria-expanded={advancedOpen}
          >
            Advanced
            {advancedOpen ? <ChevronUp className="h-3.5 w-3.5" /> : <ChevronDown className="h-3.5 w-3.5" />}
          </button>
        </div>
      </div>

      {/* Collapsible Advanced Options (hidden by default for clean UI) */}
      {advancedOpen && (
        <div className="cg-panel grid gap-3 p-3 md:grid-cols-12">
          <div className="md:col-span-3">
            <label className="mb-1 block text-[11px] text-slate-400">Filename (optional)</label>
            <input
              type="text"
              value={filename}
              onChange={(e) => setFilename(e.target.value)}
              placeholder="e.g. main.py"
              className="cg-input text-xs"
            />
          </div>
          <div className="md:col-span-3">
            <label className="mb-1 block text-[11px] text-slate-400">Analysis Mode</label>
            <select
              value={mode}
              onChange={(e) => setMode(e.target.value as AnalysisMode)}
              className="cg-input text-xs"
            >
              {ANALYSIS_MODES.map((m) => (
                <option key={m.value} value={m.value}>
                  {m.label}
                </option>
              ))}
            </select>
          </div>
          <div className="md:col-span-4">
            <label className="mb-1 block text-[11px] text-slate-400">Context (optional)</label>
            <input
              type="text"
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="e.g. authentication endpoint"
              className="cg-input text-xs"
            />
          </div>
          <div className="flex items-end justify-between gap-2 md:col-span-2">
            <label className="inline-flex cursor-pointer items-center gap-1.5 text-xs text-slate-400">
              <input
                type="checkbox"
                checked={storeSource}
                onChange={(e) => setStoreSource(e.target.checked)}
                className="rounded border-slate-600 bg-[#0d131d] text-blue-500"
              />
              Save src
            </label>
            <button
              type="button"
              onClick={() => setChatOpen(true)}
              className="cg-btn-secondary h-8 px-2.5 text-xs"
            >
              <Bot className="h-3.5 w-3.5" />
              Chat
            </button>
          </div>
        </div>
      )}

      {/* ZIP selection drawer (only shown after uploading a .zip file) */}
      {zipSession && (
        <div className="cg-panel border-blue-500/40 p-3.5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <p className="text-xs font-medium text-white">
              ZIP loaded: {zipSession.archive_name} ({zipSession.files.length} source files)
            </p>
            <div className="flex gap-2">
              <button
                type="button"
                onClick={() => {
                  api.deleteZipSession(zipSession.upload_id).catch(() => {});
                  setZipSession(null);
                }}
                className="cg-btn-secondary text-xs"
              >
                Cancel
              </button>
              <button
                type="button"
                onClick={handleAnalyzeZip}
                disabled={zipSelected.length === 0 || loading}
                className="cg-btn-primary text-xs"
              >
                Analyze {zipSelected.length} File(s)
              </button>
            </div>
          </div>
          <div className="mt-2.5 grid max-h-40 gap-1.5 overflow-y-auto sm:grid-cols-2 lg:grid-cols-3">
            {zipSession.files.map((f) => (
              <label
                key={f.path}
                className="flex cursor-pointer items-center gap-2 rounded border border-slate-800 bg-[#0d131d] px-2.5 py-1 text-xs text-slate-300"
              >
                <input
                  type="checkbox"
                  checked={zipSelected.includes(f.path)}
                  onChange={(e) => {
                    if (e.target.checked) setZipSelected((p) => [...p, f.path].slice(0, 15));
                    else setZipSelected((p) => p.filter((x) => x !== f.path));
                  }}
                />
                <span className="truncate font-mono">{f.path}</span>
              </label>
            ))}
          </div>
        </div>
      )}

      {zipSummary && (
        <div className="rounded-md border border-emerald-500/30 bg-emerald-500/10 px-3.5 py-2 text-xs text-emerald-200">
          {zipSummary}
        </div>
      )}

      {error && (
        <div className="flex items-center gap-2 rounded-md border border-red-500/35 bg-red-500/10 px-3.5 py-2 text-xs text-red-200">
          <AlertCircle className="h-4 w-4 shrink-0 text-red-400" />
          <span>{error}</span>
        </div>
      )}

      {/* Main Workspace: Editor gets 65-70% width when results appear, full width otherwise */}
      <div
        className={`grid gap-4 ${
          showResults ? 'lg:grid-cols-[minmax(0,1.85fr)_minmax(340px,1fr)]' : 'grid-cols-1'
        }`}
      >
        <div className="cg-panel h-[68vh] min-h-[460px] max-h-[820px] overflow-hidden">
          <StableCodeEditor
            ref={editorRef}
            placeholder="Paste your code here or upload a file..."
            onContentChange={handleContentChange}
          />
        </div>

        {showResults && (
          <div className="cg-panel h-[68vh] min-h-[460px] max-h-[820px] overflow-hidden">
            {loading ? (
              <div className="flex h-full flex-col items-center justify-center gap-2.5 text-center">
                <Loader2 className="h-6 w-6 animate-spin text-blue-400" />
                <p className="text-sm font-medium text-slate-200">Analyzing code...</p>
                <p className="text-xs text-slate-500">
                  Running static checks{aiStatus?.configured ? ' & Gemini review' : ''}
                </p>
              </div>
            ) : analysis ? (
              <ResultsPanel
                result={analysis.result}
                verification={verification}
                fixing={fixing}
                verifying={verifying}
                onJumpToLine={handleJumpToLine}
                onOpenDiff={handleOpenDiff}
                onApplyCode={handleApplyCode}
                onDownloadCorrected={handleDownloadCorrected}
                onFixAll={() => handleFix()}
                onFixIssue={(iss) => handleFix(iss)}
                onVerifyFix={handleVerifyFix}
                onExportReport={handleExportReport}
              />
            ) : null}
          </div>
        )}
      </div>

      {/* Diff Modal */}
      {analysis?.result.corrected_code && (
        <CodeDiffModal
          open={diffOpen}
          onClose={() => setDiffOpen(false)}
          originalCode={diffOriginal}
          correctedCode={analysis.result.corrected_code}
          language={displayedLanguage || analysis.language}
          filename={filename.trim() || `code${(displayedLanguage && LANGUAGE_EXT_MAP[displayedLanguage]) || '.txt'}`}
          changeSummary={analysis.result.change_summary}
          onApply={handleApplyCode}
        />
      )}

      {/* Contextual AI Chat Drawer */}
      <AIChatDrawer
        open={chatOpen}
        onClose={() => setChatOpen(false)}
        code={chatOpen ? editorRef.current?.getValue() ?? '' : ''}
        language={displayedLanguage || 'Unknown'}
        result={analysis?.result || null}
        aiConfigured={Boolean(aiStatus?.configured)}
      />
    </div>
  );
}
