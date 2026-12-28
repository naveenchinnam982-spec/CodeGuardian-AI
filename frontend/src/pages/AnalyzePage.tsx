import {
  AlertCircle,
  Bot,
  ChevronDown,
  ChevronUp,
  Loader2,
  Play,
  RotateCcw,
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
  MONACO_LANGUAGE_MAP,
  SUPPORTED_LANGUAGES,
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

  // Uncontrolled editor ref — zero React state updates per keystroke
  const editorRef = useRef<StableCodeEditorHandle>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const detectTimerRef = useRef<number | null>(null);
  const requestIdRef = useRef(0);
  const abortRef = useRef<AbortController | null>(null);

  const [filename, setFilename] = useState('');
  const [manualLanguage, setManualLanguage] = useState<string>('');
  const [localDet, setLocalDet] = useState<LocalDetection | null>(null);
  const [advancedOpen, setAdvancedOpen] = useState(false);
  const [mode, setMode] = useState<AnalysisMode>(defaultMode);
  const [description, setDescription] = useState('');
  const [storeSource, setStoreSource] = useState(storeSourceDefault);

  const [loading, setLoading] = useState(false);
  const [activeAction, setActiveAction] = useState<'analyze' | 'fix' | null>(null);
  const [fixing, setFixing] = useState(false);
  const [verifying, setVerifying] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [analysis, setAnalysis] = useState<AnalysisResponse | null>(null);
  const [verification, setVerification] = useState<VerificationResult | null>(null);
  const [originalSnapshot, setOriginalSnapshot] = useState<string | null>(null);
  const [fixApplied, setFixApplied] = useState(false);
  const [diffOpen, setDiffOpen] = useState(false);
  const [chatOpen, setChatOpen] = useState(false);
  const [diffOriginal, setDiffOriginal] = useState('');

  // ZIP upload state
  const [zipSession, setZipSession] = useState<ZipUploadResponse | null>(null);
  const [zipSelected, setZipSelected] = useState<string[]>([]);
  const [zipSummary, setZipSummary] = useState<string | null>(null);

  useEffect(() => {
    setMode(defaultMode);
  }, [defaultMode]);

  useEffect(() => {
    return () => {
      if (detectTimerRef.current) window.clearTimeout(detectTimerRef.current);
      abortRef.current?.abort();
    };
  }, []);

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

  // Lightweight local-only debounced language detection — zero API/AI requests while typing
  const handleContentChange = useCallback(
    (text: string) => {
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
        if (!manualLanguage && det?.monacoLanguage) {
          editorRef.current?.setLanguage(det.monacoLanguage);
        }
      }, 300);
    },
    [filename, manualLanguage]
  );

  const applyMarkers = useCallback((res: AnalysisResponse) => {
    const allIssues = [
      ...(res.result.syntax_errors || []),
      ...res.result.bugs,
      ...res.result.security_issues,
      ...res.result.performance_issues,
      ...res.result.quality_issues,
    ];
    editorRef.current?.applyIssues(allIssues);
    const monacoId =
      res.result.detection?.monaco_language || MONACO_LANGUAGE_MAP[res.language];
    if (monacoId) editorRef.current?.setLanguage(monacoId);
  }, []);

  const runAnalysis = useCallback(
    async (runMode: AnalysisMode, actionKind: 'analyze' | 'fix') => {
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
      setActiveAction(actionKind);
      setError(null);
      setZipSummary(null);
      setVerification(null);
      setFixApplied(false);

      try {
        const res = await api.analyze(
          {
            code: currentCode,
            language: manualLanguage || undefined,
            filename: filename.trim() || undefined,
            mode: runMode,
            description: description.trim() || undefined,
            store_source_code: storeSource,
          },
          controller.signal
        );
        if (myRequestId !== requestIdRef.current) return;

        setAnalysis(res);
        setDiffOriginal(currentCode);

        if ((editorRef.current?.getValue() ?? '') === currentCode) {
          applyMarkers(res);
        }

        // Only open side-by-side / preview automatically when Analyze & Fix returned valid corrected code
        if (actionKind === 'fix' && res.result.corrected_code && res.result.corrected_code.trim()) {
          // Keep original code safe until user clicks Apply Fix — never silently overwrite
          setOriginalSnapshot(currentCode);
        }
      } catch (err) {
        if ((err as Error)?.name === 'AbortError') return;
        if (myRequestId !== requestIdRef.current) return;
        setError(err instanceof Error ? err.message : 'Analysis failed.');
      } finally {
        if (myRequestId === requestIdRef.current) {
          setLoading(false);
          setActiveAction(null);
        }
      }
    },
    [filename, manualLanguage, description, storeSource, applyMarkers]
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

  const handleGenerateFix = useCallback(
    async (targetIssue?: CodeIssue) => {
      const currentCode = editorRef.current?.getValue() ?? '';
      if (!currentCode.trim()) return;
      setFixing(true);
      setError(null);
      try {
        const fixRes = await api.fixCode({
          code: currentCode,
          language: manualLanguage || (analysis?.language !== 'Unknown' ? analysis?.language : localDet?.language),
          filename: filename.trim() || undefined,
          issues: collectAllIssues(),
          target_issue_id: targetIssue?.id,
        });
        if (fixRes.ai_status !== 'completed' || !fixRes.corrected_code) {
          setError(fixRes.ai_error || 'Configure GEMINI_API_KEY on the backend to generate corrected code.');
          return;
        }
        setOriginalSnapshot(currentCode);
        setDiffOriginal(currentCode);
        if (analysis) {
          setAnalysis({
            ...analysis,
            result: {
              ...analysis.result,
              corrected_code: fixRes.corrected_code,
              change_summary: fixRes.change_summary,
              validation: fixRes.validation_status
                ? {
                    original_language: fixRes.language,
                    fixed_language: fixRes.language,
                    issues_before: collectAllIssues().length,
                    issues_after: Math.max(0, collectAllIssues().length - (fixRes.issues_fixed_count || 0)),
                    fixed_issues: [],
                    remaining_issues: [],
                    new_issues: [],
                    static_analyzers: [],
                    status:
                      fixRes.validation_status === 'improved' || fixRes.validation_status === 'no_static_issues'
                        ? fixRes.validation_status
                        : fixRes.validation_status === 'regressed'
                          ? 'regressed'
                          : 'no_change',
                    validation_label:
                      fixRes.validation_status === 'improved' || fixRes.validation_status === 'no_static_issues'
                        ? 'Fixed and validated'
                        : fixRes.validation_status === 'regressed'
                          ? 'Needs manual review'
                          : 'Fixed but not validated',
                    summary: fixRes.validation_summary || 'Static validation completed.',
                    ai_status: 'skipped',
                    disclaimer: 'Automated validation reflects available static checks only.',
                  }
                : analysis.result.validation,
            },
          });
        }
        setFixApplied(false);
      } catch (err) {
        setError(err instanceof Error ? err.message : 'Failed to generate corrected code.');
      } finally {
        setFixing(false);
      }
    },
    [analysis, localDet, manualLanguage, filename, collectAllIssues]
  );

  const handleApplyFix = useCallback((fixedCode: string) => {
    const current = editorRef.current?.getValue() ?? '';
    setOriginalSnapshot((prev) => prev ?? current);
    setDiffOriginal(current);
    editorRef.current?.setValue(fixedCode, true);
    editorRef.current?.clearIssues();
    setFixApplied(true);
  }, []);

  const handleRestoreOriginal = useCallback(() => {
    if (originalSnapshot === null) return;
    editorRef.current?.setValue(originalSnapshot, true);
    setFixApplied(false);
    if (analysis) applyMarkers(analysis);
  }, [originalSnapshot, analysis, applyMarkers]);

  const handleVerifyFix = useCallback(async () => {
    const corrected = analysis?.result.corrected_code;
    if (!corrected) return;
    const original = originalSnapshot ?? diffOriginal ?? (editorRef.current?.getValue() ?? '');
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
  }, [analysis, originalSnapshot, diffOriginal, filename, collectAllIssues, aiStatus?.configured]);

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
      setManualLanguage('');
      setOriginalSnapshot(null);
      setFixApplied(false);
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
    setManualLanguage('');
    setLocalDet(null);
    setAnalysis(null);
    setVerification(null);
    setOriginalSnapshot(null);
    setFixApplied(false);
    setError(null);
    setZipSummary(null);
  }, []);

  const handleJumpToLine = useCallback((line: number, column?: number) => {
    editorRef.current?.revealLine(line, column);
  }, []);

  const handleOpenDiff = useCallback(() => {
    setDiffOriginal(originalSnapshot ?? (editorRef.current?.getValue() ?? ''));
    setDiffOpen(true);
  }, [originalSnapshot]);

  const displayedLanguage = manualLanguage
    ? manualLanguage
    : analysis?.language && analysis.language !== 'Unknown'
      ? analysis.language
      : localDet?.recognized
        ? localDet.language
        : null;

  const needsManualLanguage = analysis?.language === 'Unknown' && !manualLanguage;

  const handleDownloadCorrected = useCallback(() => {
    if (!analysis?.result.corrected_code) return;
    const ext = (displayedLanguage && LANGUAGE_EXT_MAP[displayedLanguage]) || '.txt';
    const base = filename.trim() || `code${ext}`;
    const fixedName = base.includes('.') ? base.replace(/(\.[^.]+)$/, '.fixed$1') : `${base}.fixed`;
    triggerDownload(new Blob([analysis.result.corrected_code], { type: 'text/plain;charset=utf-8' }), fixedName);
  }, [analysis, displayedLanguage, filename]);

  const showResults = Boolean(analysis || loading);

  return (
    <div className="mx-auto flex w-full max-w-[1600px] min-w-0 flex-col gap-3">
      {/* Minimal Top Toolbar */}
      <div className="flex min-w-0 flex-col items-stretch justify-between gap-3 sm:flex-row sm:flex-wrap sm:items-center">
        <div className="mr-auto min-w-0 w-full sm:min-w-[220px]">
          <div className="flex items-center gap-2">
            <span className="rounded-full border border-cyan-300/30 bg-gradient-to-r from-cyan-400/15 via-blue-500/15 to-violet-500/15 px-3 py-1 text-[10px] font-bold uppercase tracking-[0.2em] text-cyan-200 shadow-[0_0_22px_rgba(34,211,238,0.08)]">AI Workspace</span>
            <span className="h-1.5 w-1.5 rounded-full bg-emerald-400 shadow-[0_0_10px_#34d399]" />
            <span className="text-[10px] font-medium uppercase tracking-wider text-slate-500">Ready to analyze</span>
          </div>
          <h1 className="cg-analyzer-heading mt-1 text-2xl font-black tracking-tight sm:text-3xl">Code Analyzer</h1>
          <p className="mt-1 text-sm text-slate-300/90">Find bugs, uncover security risks, and improve your code with AI.</p>
        </div>

        <div className="flex w-full min-w-0 flex-wrap items-center gap-2 sm:w-auto">
          <select
            value={manualLanguage}
            onChange={(e) => {
              const lang = e.target.value;
              setManualLanguage(lang);
              if (lang && MONACO_LANGUAGE_MAP[lang]) {
                editorRef.current?.setLanguage(MONACO_LANGUAGE_MAP[lang]);
              } else if (!lang && localDet?.monacoLanguage) {
                editorRef.current?.setLanguage(localDet.monacoLanguage);
              }
            }}
            className="cg-input h-9 min-w-0 flex-1 py-1 text-xs sm:w-auto sm:flex-none sm:min-w-[140px]"
            aria-label="Programming language"
          >
            <option value="">
              {displayedLanguage && !manualLanguage
                ? `Auto: ${displayedLanguage}`
                : 'Auto Detect'}
            </option>
            {SUPPORTED_LANGUAGES.map((l) => (
              <option key={l} value={l}>
                {l}
              </option>
            ))}
          </select>

          <input ref={fileInputRef} type="file" onChange={handleUpload} className="hidden" />
          <button type="button" onClick={() => fileInputRef.current?.click()} className="cg-btn-secondary min-h-9 text-xs">
            <Upload className="h-3.5 w-3.5" />
            Upload File
          </button>

          {originalSnapshot !== null && fixApplied && (
            <button type="button" onClick={handleRestoreOriginal} className="cg-btn-secondary h-8 text-xs">
              <RotateCcw className="h-3.5 w-3.5" />
              Restore Original
            </button>
          )}

          <button type="button" onClick={handleClear} className="cg-btn-secondary h-8 text-xs">
            <Trash2 className="h-3.5 w-3.5" />
            Clear
          </button>

          <button
            type="button"
            onClick={() => runAnalysis(mode, 'analyze')}
            disabled={loading}
            className="cg-btn-secondary h-9 text-xs"
          >
            {loading && activeAction === 'analyze' ? (
              <Loader2 className="h-3.5 w-3.5 animate-spin" />
            ) : (
              <Play className="h-3.5 w-3.5" />
            )}
            Analyze Code
          </button>

          <button
            type="button"
            onClick={() => runAnalysis('fix', 'fix')}
            disabled={loading}
            className="cg-btn-primary min-h-9 px-4 text-xs font-bold shadow-[0_8px_25px_rgba(59,130,246,0.22)]"
          >
            {loading && activeAction === 'fix' ? (
              <Loader2 className="h-3.5 w-3.5 animate-spin" />
            ) : (
              <Wrench className="h-3.5 w-3.5" />
            )}
            FIX ALL ERRORS
          </button>

          <button
            type="button"
            onClick={() => setAdvancedOpen((o) => !o)}
            className="inline-flex h-8 items-center gap-1 rounded-md px-2 text-xs text-slate-400 hover:bg-slate-800/70 hover:text-slate-200"
            aria-expanded={advancedOpen}
          >
            More
            {advancedOpen ? <ChevronUp className="h-3.5 w-3.5" /> : <ChevronDown className="h-3.5 w-3.5" />}
          </button>
        </div>
      </div>

      {/* Inline manual fallback prompt ONLY when language genuinely cannot be determined */}
      {needsManualLanguage && (
        <div className="flex flex-wrap items-center gap-2 rounded-md border border-amber-500/30 bg-amber-500/10 px-3.5 py-2 text-xs text-amber-200">
          <span>Language could not be determined automatically. Select it to analyze:</span>
          <select
            value={manualLanguage}
            onChange={(e) => {
              const lang = e.target.value;
              setManualLanguage(lang);
              if (lang && MONACO_LANGUAGE_MAP[lang]) {
                editorRef.current?.setLanguage(MONACO_LANGUAGE_MAP[lang]);
              }
            }}
            className="cg-input w-auto py-1 text-xs"
          >
            <option value="">Select language...</option>
            {SUPPORTED_LANGUAGES.map((l) => (
              <option key={l} value={l}>
                {l}
              </option>
            ))}
          </select>
        </div>
      )}

      {/* Collapsible Advanced Options */}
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
            <button type="button" onClick={() => setChatOpen(true)} className="cg-btn-secondary h-8 px-2.5 text-xs">
              <Bot className="h-3.5 w-3.5" />
              Chat
            </button>
          </div>
        </div>
      )}

      {/* ZIP selection banner */}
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

      {/* Main Split Workspace: Larger Editor + Compact Results Panel */}
      <div
        className={`grid min-w-0 gap-4 ${
          showResults ? 'xl:grid-cols-[minmax(0,1.5fr)_minmax(360px,1fr)]' : 'grid-cols-1'
        }`}
      >
        <div className="cg-panel h-[62vh] min-h-[360px] max-h-[840px] min-w-0 overflow-hidden sm:h-[72vh] sm:min-h-[480px]">
          <StableCodeEditor
            ref={editorRef}
            placeholder="Paste your code here or upload a file..."
            onContentChange={handleContentChange}
          />
        </div>

        {showResults && (
          <div className="cg-panel h-[62vh] min-h-[360px] max-h-[840px] min-w-0 w-full overflow-hidden sm:h-[72vh] sm:min-h-[480px]">
            {loading ? (
              <div className="flex h-full flex-col items-center justify-center gap-2.5 text-center">
                <Loader2 className="h-6 w-6 animate-spin text-blue-400" />
                <p className="text-sm font-medium text-slate-200">
                  {activeAction === 'fix' ? 'Analyzing & generating fix...' : 'Analyzing code...'}
                </p>
                <p className="text-xs text-slate-500">
                  Running static checks{aiStatus?.configured ? ' & Gemini AI' : ''}
                </p>
              </div>
            ) : analysis ? (
              <ResultsPanel
                result={analysis.result}
                verification={verification}
                fixApplied={fixApplied}
                hasOriginalSnapshot={originalSnapshot !== null}
                fixing={fixing}
                verifying={verifying}
                onJumpToLine={handleJumpToLine}
                onOpenDiff={handleOpenDiff}
                onApplyFix={handleApplyFix}
                onRestoreOriginal={handleRestoreOriginal}
                onDownloadCorrected={handleDownloadCorrected}
                onVerifyFix={handleVerifyFix}
                onFixAll={() => handleGenerateFix()}
                onFixIssue={(iss) => handleGenerateFix(iss)}
              />
            ) : null}
          </div>
        )}
      </div>

      {/* Side-by-Side Diff Modal */}
      {analysis?.result.corrected_code && (
        <CodeDiffModal
          open={diffOpen}
          onClose={() => setDiffOpen(false)}
          originalCode={diffOriginal || (editorRef.current?.getValue() ?? '')}
          correctedCode={analysis.result.corrected_code}
          language={displayedLanguage || analysis.language}
          filename={filename.trim() || `code${(displayedLanguage && LANGUAGE_EXT_MAP[displayedLanguage]) || '.txt'}`}
          changeSummary={analysis.result.change_summary}
          onApply={handleApplyFix}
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
