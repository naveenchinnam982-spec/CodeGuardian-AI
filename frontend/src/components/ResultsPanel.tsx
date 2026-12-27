import {
  AlertTriangle,
  Check,
  CheckCircle2,
  Copy,
  Download,
  GitCompare,
  Loader2,
  RotateCcw,
  ShieldCheck,
  Wrench,
} from 'lucide-react';
import { memo, useEffect, useMemo, useState } from 'react';
import type { AnalysisResult, CodeIssue, VerificationResult } from '../types/api';
import { SeverityBadge } from './SeverityBadge';

type TabKey = 'all' | 'errors' | 'warnings' | 'fixed';

interface ResultsPanelProps {
  result: AnalysisResult;
  verification?: VerificationResult | null;
  fixApplied?: boolean;
  hasOriginalSnapshot?: boolean;
  fixing?: boolean;
  verifying?: boolean;
  onJumpToLine: (line: number, column?: number) => void;
  onOpenDiff: () => void;
  onApplyFix?: (code: string) => void;
  onRestoreOriginal?: () => void;
  onDownloadCorrected?: () => void;
  onVerifyFix?: () => void;
  onFixAll?: () => void;
  onFixIssue?: (issue: CodeIssue) => void;
}

function ResultsPanelInner({
  result,
  verification,
  fixApplied = false,
  hasOriginalSnapshot = false,
  fixing = false,
  verifying = false,
  onJumpToLine,
  onOpenDiff,
  onApplyFix,
  onRestoreOriginal,
  onDownloadCorrected,
  onVerifyFix,
  onFixAll,
  onFixIssue,
}: ResultsPanelProps) {
  const effectiveVerification = verification || result.validation || null;
  const hasFix = Boolean(result.corrected_code && result.corrected_code.trim());
  const [activeTab, setActiveTab] = useState<TabKey>(hasFix ? 'fixed' : 'all');
  const [copiedFix, setCopiedFix] = useState(false);

  // Switch cleanly to Fixed Code tab when a new fix arrives
  useEffect(() => {
    if (hasFix) setActiveTab('fixed');
  }, [result.corrected_code, hasFix]);

  const allIssues = useMemo<CodeIssue[]>(
    () => [
      ...(result.syntax_errors || []),
      ...result.bugs,
      ...result.security_issues,
      ...result.performance_issues,
      ...result.quality_issues,
      ...result.suggestions,
    ],
    [result]
  );

  const errorIssues = useMemo(
    () => allIssues.filter((i) => i.severity === 'Critical' || i.severity === 'High' || i.category === 'Syntax Error'),
    [allIssues]
  );

  const warningIssues = useMemo(
    () => allIssues.filter((i) => !(i.severity === 'Critical' || i.severity === 'High' || i.category === 'Syntax Error')),
    [allIssues]
  );

  const criticalCount = allIssues.filter((i) => i.severity === 'Critical').length;
  const fixedCount = effectiveVerification ? effectiveVerification.fixed_issues.length : 0;
  const unresolvedCount = effectiveVerification ? effectiveVerification.remaining_issues.length : allIssues.length;

  const statusLabel = effectiveVerification?.validation_label
    || (hasFix ? 'Fixed but not validated' : null);

  const statusClass =
    statusLabel === 'Fixed and validated'
      ? 'border-emerald-500/35 bg-emerald-500/10 text-emerald-300'
      : statusLabel === 'Needs manual review'
        ? 'border-red-500/35 bg-red-500/10 text-red-300'
        : 'border-amber-500/35 bg-amber-500/10 text-amber-200';

  const tabs: Array<{ key: TabKey; label: string; count?: number }> = [
    { key: 'all', label: 'All Issues', count: allIssues.length },
    { key: 'errors', label: 'Errors', count: errorIssues.length },
    { key: 'warnings', label: 'Warnings', count: warningIssues.length },
    { key: 'fixed', label: 'Fixed Code' },
  ];

  const copyFix = async () => {
    if (!result.corrected_code) return;
    await navigator.clipboard.writeText(result.corrected_code);
    setCopiedFix(true);
    setTimeout(() => setCopiedFix(false), 1800);
  };

  const renderIssueList = (items: CodeIssue[], emptyText: string) => {
    if (items.length === 0) {
      return (
        <div className="flex flex-col items-center justify-center rounded-md border border-dashed border-slate-800 py-10 text-center">
          <CheckCircle2 className="mb-1.5 h-5 w-5 text-emerald-500/80" />
          <p className="text-xs text-slate-300">{emptyText}</p>
        </div>
      );
    }

    return (
      <div className="min-w-0 space-y-2.5">
        {items.map((issue, idx) => (
          <div
            key={`${issue.id}-${issue.line_number ?? 'g'}-${idx}`}
            onClick={() => issue.line_number && onJumpToLine(issue.line_number, issue.column_number || 1)}
            className={`min-w-0 max-w-full overflow-hidden rounded-md border border-slate-800 bg-[#0d131d] p-3.5 transition-colors ${
              issue.line_number ? 'cursor-pointer hover:border-blue-500/50' : ''
            }`}
          >
            <div className="flex min-w-0 flex-wrap items-center justify-between gap-2">
              <div className="flex min-w-0 flex-wrap items-center gap-1.5">
                <span className="font-mono text-[11px] font-semibold text-slate-400">#{idx + 1}</span>
                <SeverityBadge level={issue.severity} />
                <span className="rounded bg-slate-800 px-1.5 py-0.5 text-[10px] text-slate-300">
                  {issue.category}
                </span>
              </div>

              <div className="flex shrink-0 flex-wrap items-center gap-2">
                {issue.line_number && (
                  <span className="whitespace-nowrap font-mono text-[11px] text-blue-400">
                    Line {issue.line_number}
                    {issue.column_number ? `, Col ${issue.column_number}` : ''}
                  </span>
                )}
                {onFixIssue && (
                  <button
                    type="button"
                    onClick={(e) => {
                      e.stopPropagation();
                      onFixIssue(issue);
                    }}
                    disabled={fixing}
                    className="inline-flex shrink-0 items-center gap-1 whitespace-nowrap rounded border border-slate-700 bg-slate-800/80 px-2 py-0.5 text-[11px] text-slate-200 hover:border-blue-500/50 hover:text-white disabled:opacity-50"
                  >
                    <Wrench className="h-3 w-3" />
                    Fix This Error
                  </button>
                )}
              </div>
            </div>

            {issue.file_path && issue.file_path !== 'untitled' && (
              <p className="mt-1 truncate font-mono text-[10px] text-slate-500">{issue.file_path}</p>
            )}

            <h4 className="mt-1.5 break-words text-sm font-medium text-white">{issue.title}</h4>

            {issue.code_snippet && (
              <pre className="mt-2 max-w-full overflow-x-auto rounded border border-red-500/20 bg-[#090d14] px-2.5 py-1.5 font-mono text-xs text-red-200/90">
                <code>{issue.code_snippet}</code>
              </pre>
            )}

            <p className="mt-2 break-words text-xs leading-relaxed text-slate-400">{issue.description}</p>
            <p className="mt-1.5 break-words text-xs text-slate-300">
              <span className="font-medium text-blue-400">Suggested correction: </span>
              {issue.recommendation}
            </p>
          </div>
        ))}
      </div>
    );
  };

  return (
    <div className="flex h-full w-full min-w-0 min-h-0 flex-col overflow-hidden">
      {/* Compact Stats Bar (wraps cleanly, never clips) */}
      <div className="flex min-w-0 flex-wrap items-center gap-x-3 gap-y-1 border-b border-slate-800 px-3.5 py-2.5 text-[11px]">
        <span className="font-semibold text-white">{result.language}</span>
        <span className="whitespace-nowrap text-slate-400">Total: <strong className="text-slate-100">{allIssues.length}</strong></span>
        <span className="whitespace-nowrap text-slate-400">Critical: <strong className="text-red-300">{criticalCount}</strong></span>
        <span className="whitespace-nowrap text-slate-400">Warnings: <strong className="text-yellow-200">{warningIssues.length}</strong></span>
        <span className="whitespace-nowrap text-slate-400">Fixed: <strong className="text-emerald-300">{fixedCount}</strong></span>
        <span className="whitespace-nowrap text-slate-400">Unresolved: <strong className="text-slate-100">{unresolvedCount}</strong></span>
      </div>

      {/* 4 Clean Tabs (wraps gracefully without slicing "Fixed Code") */}
      <div className="flex min-w-0 flex-wrap gap-1 border-b border-slate-800 bg-[#0d131d] px-3 py-1.5">
        {tabs.map((tab) => {
          const active = activeTab === tab.key;
          return (
            <button
              key={tab.key}
              type="button"
              onClick={() => setActiveTab(tab.key)}
              className={`inline-flex shrink-0 items-center gap-1.5 whitespace-nowrap rounded-md px-2.5 py-1.5 text-[11px] font-medium transition-colors ${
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

      {/* Scrollable Body (strictly constrained to panel width) */}
      <div className="min-w-0 flex-1 space-y-3 overflow-y-auto overflow-x-hidden p-3.5">
        {result.ai_error && (
          <div className="flex min-w-0 items-start gap-2 rounded-md border border-amber-500/30 bg-amber-500/10 p-3 text-xs text-amber-200">
            <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-amber-400" />
            <span className="min-w-0 break-words">{result.ai_error}</span>
          </div>
        )}

        {activeTab === 'all' && renderIssueList(allIssues, 'No issues detected by the checks that ran.')}
        {activeTab === 'errors' && renderIssueList(errorIssues, 'No critical/high or syntax errors detected.')}
        {activeTab === 'warnings' && renderIssueList(warningIssues, 'No warnings or suggestions reported.')}

        {activeTab === 'fixed' && (
          <div className="min-w-0 space-y-3">
            {hasFix ? (
              <>
                <div className="flex flex-wrap items-center justify-between gap-2">
                  {statusLabel && (
                    <span className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-[11px] font-medium ${statusClass}`}>
                      <CheckCircle2 className="h-3 w-3" />
                      {fixApplied ? 'Applied • ' : ''}
                      {statusLabel}
                    </span>
                  )}
                  {effectiveVerification && (
                    <span className="font-mono text-[11px] text-slate-400">
                      Before: {effectiveVerification.issues_before} → After: {effectiveVerification.issues_after}
                    </span>
                  )}
                </div>

                {effectiveVerification && (
                  <p className="break-words text-xs text-slate-400">{effectiveVerification.summary}</p>
                )}

                {result.change_summary.length > 0 && (
                  <div className="rounded-md border border-slate-800 bg-[#0d131d] p-3 text-xs">
                    <p className="mb-1 font-medium text-blue-400">Changes Made</p>
                    <ul className="list-inside list-disc space-y-0.5 break-words text-slate-300">
                      {result.change_summary.map((c, i) => (
                        <li key={i}>{c}</li>
                      ))}
                    </ul>
                  </div>
                )}

                <pre className="max-h-72 max-w-full overflow-auto rounded-md border border-slate-800 bg-[#090d14] p-3 font-mono text-xs leading-relaxed text-slate-100">
                  <code>{result.corrected_code}</code>
                </pre>

                <p className="text-[11px] leading-relaxed text-slate-400">
                  Applying replaces the code in the editor with the corrected version. It does not save over your original file or publish anything. Use <strong className="text-slate-300">Compare Diff</strong> to review changes first, or <strong className="text-slate-300">Restore Original Code</strong> to undo.
                </p>
                <div className="flex flex-wrap gap-2">
                  {onApplyFix && (
                    <button
                      type="button"
                      onClick={() => onApplyFix(result.corrected_code!)}
                      disabled={fixApplied}
                      title="Replaces the code currently shown in the editor. It does not change the original file on your device."
                      className="cg-btn-primary text-xs disabled:cursor-default disabled:opacity-70"
                    >
                      {fixApplied ? <CheckCircle2 className="h-3.5 w-3.5" /> : <Check className="h-3.5 w-3.5" />}
                      {fixApplied ? 'Applied to Editor' : 'Apply Fixes to Editor'}
                    </button>
                  )}
                  <button type="button" onClick={onOpenDiff} className="cg-btn-secondary text-xs">
                    <GitCompare className="h-3.5 w-3.5" />
                    Compare Diff
                  </button>
                  <button type="button" onClick={copyFix} className="cg-btn-secondary text-xs">
                    {copiedFix ? <Check className="h-3.5 w-3.5 text-emerald-400" /> : <Copy className="h-3.5 w-3.5" />}
                    {copiedFix ? 'Copied' : 'Copy Fixed Code'}
                  </button>
                  {onDownloadCorrected && (
                    <button type="button" onClick={onDownloadCorrected} className="cg-btn-secondary text-xs">
                      <Download className="h-3.5 w-3.5" />
                      Download Fixed Code
                    </button>
                  )}
                  {onVerifyFix && (
                    <button
                      type="button"
                      onClick={onVerifyFix}
                      disabled={verifying}
                      className="cg-btn-secondary text-xs"
                    >
                      {verifying ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <ShieldCheck className="h-3.5 w-3.5" />}
                      Validate Fixes
                    </button>
                  )}
                  {hasOriginalSnapshot && onRestoreOriginal && (
                    <button type="button" onClick={onRestoreOriginal} className="cg-btn-secondary text-xs">
                      <RotateCcw className="h-3.5 w-3.5" />
                      Restore Original Code
                    </button>
                  )}
                </div>
              </>
            ) : (
              <div className="flex flex-col items-center justify-center rounded-md border border-dashed border-slate-800 px-4 py-10 text-center">
                <p className="break-words text-xs text-slate-400">
                  {result.ai_status === 'completed'
                    ? 'No code rewrite was returned for this snippet.'
                    : 'Gemini AI must be configured on the backend to generate automatic fixes.'}
                </p>
                {onFixAll && (
                  <button
                    type="button"
                    onClick={onFixAll}
                    disabled={fixing}
                    className="cg-btn-primary mt-3 text-xs"
                  >
                    {fixing ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Wrench className="h-3.5 w-3.5" />}
                    FIX ALL ERRORS
                  </button>
                )}
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}

export const ResultsPanel = memo(ResultsPanelInner);
