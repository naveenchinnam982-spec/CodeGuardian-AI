import {
  AlertTriangle,
  Check,
  CheckCircle2,
  Copy,
  Download,
  ExternalLink,
  GitCompare,
  Loader2,
  ShieldAlert,
  ShieldCheck,
  Wrench,
} from 'lucide-react';
import { memo, useMemo, useState } from 'react';
import type { AnalysisResult, CodeIssue, VerificationResult } from '../types/api';
import { SeverityBadge, VerificationBadge } from './SeverityBadge';

type TabKey = 'overview' | 'errors' | 'security' | 'corrected';

interface ResultsPanelProps {
  result: AnalysisResult;
  verification?: VerificationResult | null;
  fixing?: boolean;
  verifying?: boolean;
  onJumpToLine: (line: number) => void;
  onOpenDiff: () => void;
  onApplyCode?: (code: string) => void;
  onDownloadCorrected?: () => void;
  onFixAll?: () => void;
  onFixIssue?: (issue: CodeIssue) => void;
  onVerifyFix?: () => void;
  onExportReport?: (format: 'pdf' | 'markdown' | 'json') => void;
}

function ResultsPanelInner({
  result,
  verification,
  fixing = false,
  verifying = false,
  onJumpToLine,
  onOpenDiff,
  onApplyCode,
  onDownloadCorrected,
  onFixAll,
  onFixIssue,
  onVerifyFix,
  onExportReport,
}: ResultsPanelProps) {
  const [activeTab, setActiveTab] = useState<TabKey>('overview');
  const [copiedFix, setCopiedFix] = useState(false);

  const errorIssues = useMemo(
    () => [...(result.syntax_errors || []), ...result.bugs],
    [result.syntax_errors, result.bugs]
  );

  const otherSuggestions = useMemo(
    () => [...result.performance_issues, ...result.quality_issues, ...result.suggestions],
    [result.performance_issues, result.quality_issues, result.suggestions]
  );

  const tabs: Array<{ key: TabKey; label: string; count?: number }> = [
    { key: 'overview', label: 'Overview' },
    { key: 'errors', label: 'Errors', count: errorIssues.length },
    { key: 'security', label: 'Security', count: result.security_issues.length },
    { key: 'corrected', label: 'Corrected Code' },
  ];

  const renderIssueCard = (issue: CodeIssue) => (
    <div
      key={`${issue.id}-${issue.line_number ?? 'g'}`}
      onClick={() => issue.line_number && onJumpToLine(issue.line_number)}
      className={`rounded-md border border-slate-800 bg-[#0d131d] p-3.5 transition-colors ${
        issue.line_number ? 'cursor-pointer hover:border-blue-500/50' : ''
      }`}
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-1.5">
          <SeverityBadge level={issue.severity} />
          <VerificationBadge verification={issue.verification} />
        </div>
        <div className="flex items-center gap-2">
          {issue.line_number && (
            <span className="font-mono text-[11px] text-blue-400">Line {issue.line_number}</span>
          )}
          {onFixIssue && (
            <button
              type="button"
              onClick={(e) => {
                e.stopPropagation();
                onFixIssue(issue);
              }}
              disabled={fixing}
              className="inline-flex items-center gap-1 rounded border border-slate-700 bg-slate-800/80 px-2 py-0.5 text-[11px] text-slate-200 hover:border-blue-500/50 hover:text-white disabled:opacity-50"
            >
              <Wrench className="h-3 w-3" />
              Fix
            </button>
          )}
        </div>
      </div>

      <h4 className="mt-2 text-sm font-medium text-white">{issue.title}</h4>
      <p className="mt-1 text-xs leading-relaxed text-slate-400">{issue.description}</p>

      <div className="mt-2.5 rounded border border-slate-800/80 bg-[#111722] px-2.5 py-2 text-xs text-slate-300">
        <span className="font-medium text-blue-400">Fix: </span>
        {issue.recommendation}
      </div>

      {issue.code_example && (
        <pre className="mt-2 overflow-x-auto rounded border border-slate-800 bg-[#090d14] p-2.5 font-mono text-xs text-slate-200">
          <code>{issue.code_example}</code>
        </pre>
      )}

      {issue.reference_url && (
        <a
          href={issue.reference_url}
          target="_blank"
          rel="noreferrer"
          onClick={(e) => e.stopPropagation()}
          className="mt-2 inline-flex items-center gap-1 text-[11px] text-blue-400 hover:underline"
        >
          Reference <ExternalLink className="h-3 w-3" />
        </a>
      )}
    </div>
  );

  const renderEmpty = (text: string) => (
    <div className="flex flex-col items-center justify-center rounded-md border border-dashed border-slate-800 py-10 text-center">
      <CheckCircle2 className="mb-2 h-6 w-6 text-emerald-500/70" />
      <p className="text-xs font-medium text-slate-300">{text}</p>
    </div>
  );

  const copyFix = async () => {
    if (!result.corrected_code) return;
    await navigator.clipboard.writeText(result.corrected_code);
    setCopiedFix(true);
    setTimeout(() => setCopiedFix(false), 1800);
  };

  return (
    <div className="flex h-full min-h-0 flex-col">
      {/* Compact Metrics Strip */}
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-800 px-4 py-3">
        <div className="flex flex-wrap items-center gap-4 text-xs">
          <div>
            <span className="block text-[10px] uppercase tracking-wider text-slate-500">Language</span>
            <span className="font-semibold text-white">{result.language}</span>
          </div>
          <div>
            <span className="block text-[10px] uppercase tracking-wider text-slate-500">Findings</span>
            <span className="font-semibold text-white">{result.total_issues}</span>
          </div>
          <div>
            <span className="block text-[10px] uppercase tracking-wider text-slate-500">Quality</span>
            <span className="font-semibold text-white">{result.quality_score}/100</span>
          </div>
          <div>
            <span className="block text-[10px] uppercase tracking-wider text-slate-500">Risk</span>
            <SeverityBadge level={result.risk_level} />
          </div>
        </div>
      </div>

      {/* 4 Clean Tabs */}
      <div className="flex gap-1 overflow-x-auto border-b border-slate-800 bg-[#0d131d] px-3 py-1.5">
        {tabs.map((tab) => {
          const active = activeTab === tab.key;
          return (
            <button
              key={tab.key}
              type="button"
              onClick={() => setActiveTab(tab.key)}
              className={`inline-flex shrink-0 items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-medium transition-colors ${
                active
                  ? 'bg-blue-600/20 text-blue-300'
                  : 'text-slate-400 hover:bg-slate-800/70 hover:text-slate-200'
              }`}
            >
              {tab.label}
              {typeof tab.count === 'number' && (
                <span className="rounded bg-slate-800 px-1.5 text-[10px] text-slate-300">{tab.count}</span>
              )}
            </button>
          );
        })}
      </div>

      {/* Tab Body */}
      <div className="flex-1 space-y-3 overflow-y-auto p-4">
        {result.ai_error && (
          <div className="flex items-start gap-2 rounded-md border border-amber-500/30 bg-amber-500/10 p-3 text-xs text-amber-200">
            <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-amber-400" />
            <span>{result.ai_error}</span>
          </div>
        )}

        {activeTab === 'overview' && (
          <div className="space-y-4">
            <div className="rounded-md border border-slate-800 bg-[#0d131d] p-3.5">
              <p className="text-xs leading-relaxed text-slate-200">{result.summary}</p>
              <p className="mt-2.5 border-t border-slate-800/80 pt-2 text-[11px] text-slate-500">
                {result.disclaimer}
              </p>
            </div>

            {result.explanation && (
              <div className="space-y-2 rounded-md border border-slate-800 bg-[#0d131d] p-3.5 text-xs">
                <h4 className="font-semibold text-white">Explanation</h4>
                <p className="text-slate-300">{result.explanation.overview}</p>
                {(result.explanation.time_complexity || result.explanation.space_complexity) && (
                  <p className="font-mono text-[11px] text-blue-400">
                    {result.explanation.time_complexity ? `Time: ${result.explanation.time_complexity}` : ''}
                    {result.explanation.time_complexity && result.explanation.space_complexity ? '  •  ' : ''}
                    {result.explanation.space_complexity ? `Space: ${result.explanation.space_complexity}` : ''}
                  </p>
                )}
              </div>
            )}

            {otherSuggestions.length > 0 && (
              <div className="space-y-2">
                <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-400">
                  Suggestions & Quality ({otherSuggestions.length})
                </h4>
                {otherSuggestions.map(renderIssueCard)}
              </div>
            )}

            <div className="space-y-1.5">
              <h4 className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                Analyzers Executed
              </h4>
              {result.static_analyzers.map((st) => (
                <div
                  key={st.name}
                  className="flex items-center justify-between gap-2 rounded-md border border-slate-800/80 bg-[#0d131d] px-3 py-1.5 text-xs"
                >
                  <span className="truncate text-slate-300">{st.name}</span>
                  <span
                    className={`shrink-0 text-[11px] ${
                      st.status === 'executed' ? 'text-emerald-400' : 'text-slate-500'
                    }`}
                  >
                    {st.status}
                  </span>
                </div>
              ))}
            </div>
          </div>
        )}

        {activeTab === 'errors' && (
          <div className="space-y-2.5">
            {errorIssues.length === 0
              ? renderEmpty('No syntax errors or bugs detected.')
              : errorIssues.map(renderIssueCard)}
          </div>
        )}

        {activeTab === 'security' && (
          <div className="space-y-2.5">
            {result.security_issues.length === 0 ? (
              <div className="flex flex-col items-center justify-center rounded-md border border-dashed border-slate-800 py-10 text-center">
                <ShieldAlert className="mb-2 h-6 w-6 text-slate-500" />
                <p className="text-xs font-medium text-slate-300">No security issues flagged.</p>
              </div>
            ) : (
              result.security_issues.map(renderIssueCard)
            )}
          </div>
        )}

        {activeTab === 'corrected' && (
          <div className="space-y-3">
            {result.corrected_code ? (
              <>
                <div className="flex flex-wrap gap-2">
                  <button type="button" onClick={onOpenDiff} className="cg-btn-primary text-xs">
                    <GitCompare className="h-3.5 w-3.5" />
                    Compare Diff
                  </button>
                  {onVerifyFix && (
                    <button
                      type="button"
                      onClick={onVerifyFix}
                      disabled={verifying}
                      className="cg-btn-secondary text-xs"
                    >
                      {verifying ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <ShieldCheck className="h-3.5 w-3.5" />}
                      Verify Fixed Code
                    </button>
                  )}
                  <button type="button" onClick={copyFix} className="cg-btn-secondary text-xs">
                    {copiedFix ? <Check className="h-3.5 w-3.5 text-emerald-400" /> : <Copy className="h-3.5 w-3.5" />}
                    {copiedFix ? 'Copied' : 'Copy'}
                  </button>
                  {onDownloadCorrected && (
                    <button type="button" onClick={onDownloadCorrected} className="cg-btn-secondary text-xs">
                      <Download className="h-3.5 w-3.5" />
                      Download
                    </button>
                  )}
                  {onApplyCode && (
                    <button
                      type="button"
                      onClick={() => onApplyCode(result.corrected_code!)}
                      className="cg-btn-secondary text-xs"
                    >
                      Accept Fix
                    </button>
                  )}
                </div>

                {verification && (
                  <div className="rounded-md border border-slate-700 bg-[#0d131d] p-3 text-xs">
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-semibold text-white">Verification: {verification.status}</span>
                      <span className="font-mono text-slate-300">
                        Before: {verification.issues_before} → After: {verification.issues_after}
                      </span>
                    </div>
                    <p className="mt-1 text-slate-400">{verification.summary}</p>
                  </div>
                )}

                {result.change_summary.length > 0 && (
                  <div className="rounded-md border border-slate-800 bg-[#0d131d] p-3 text-xs">
                    <p className="mb-1 font-medium text-blue-400">Changes Made</p>
                    <ul className="list-inside list-disc space-y-0.5 text-slate-300">
                      {result.change_summary.map((c, i) => (
                        <li key={i}>{c}</li>
                      ))}
                    </ul>
                  </div>
                )}

                <pre className="overflow-x-auto rounded-md border border-slate-800 bg-[#090d14] p-3.5 font-mono text-xs leading-relaxed text-slate-100">
                  <code>{result.corrected_code}</code>
                </pre>
              </>
            ) : (
              <div className="flex flex-col items-center justify-center rounded-md border border-dashed border-slate-800 py-10 text-center">
                <p className="text-xs text-slate-400">
                  {result.ai_status === 'completed'
                    ? 'No corrected code was needed for this snippet.'
                    : 'Set GEMINI_API_KEY in backend/.env to generate corrected code.'}
                </p>
                {onFixAll && (
                  <button
                    type="button"
                    onClick={onFixAll}
                    disabled={fixing}
                    className="cg-btn-primary mt-3 text-xs"
                  >
                    <Wrench className="h-3.5 w-3.5" />
                    Analyze &amp; Fix
                  </button>
                )}
              </div>
            )}
          </div>
        )}
      </div>

      {/* Minimal Footer Export */}
      {onExportReport && (
        <div className="flex items-center justify-end gap-3 border-t border-slate-800 bg-[#0d131d] px-4 py-2 text-[11px] text-slate-400">
          <span>Export:</span>
          <button type="button" onClick={() => onExportReport('pdf')} className="hover:text-blue-400">
            PDF
          </button>
          <button type="button" onClick={() => onExportReport('markdown')} className="hover:text-blue-400">
            Markdown
          </button>
          <button type="button" onClick={() => onExportReport('json')} className="hover:text-blue-400">
            JSON
          </button>
        </div>
      )}
    </div>
  );
}

export const ResultsPanel = memo(ResultsPanelInner);
