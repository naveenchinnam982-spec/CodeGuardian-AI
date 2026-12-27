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
import { memo, useMemo, useState } from 'react';
import type { AnalysisResult, CodeIssue, VerificationResult } from '../types/api';
import { SeverityBadge } from './SeverityBadge';

interface ResultsPanelProps {
  result: AnalysisResult;
  verification?: VerificationResult | null;
  fixApplied?: boolean;
  hasOriginalSnapshot?: boolean;
  fixing?: boolean;
  verifying?: boolean;
  onJumpToLine: (line: number) => void;
  onOpenDiff: () => void;
  onApplyFix?: (code: string) => void;
  onRestoreOriginal?: () => void;
  onDownloadCorrected?: () => void;
  onVerifyFix?: () => void;
  onFixAll?: () => void;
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
}: ResultsPanelProps) {
  const [copiedFix, setCopiedFix] = useState(false);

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

  const hasFix = Boolean(result.corrected_code && result.corrected_code.trim());
  const fixedCount = verification ? verification.fixed_issues.length : undefined;

  const copyFix = async () => {
    if (!result.corrected_code) return;
    await navigator.clipboard.writeText(result.corrected_code);
    setCopiedFix(true);
    setTimeout(() => setCopiedFix(false), 1800);
  };

  return (
    <div className="flex h-full min-h-0 flex-col">
      {/* Compact Header: Language + Error Count + Fix Status */}
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-800 px-4 py-3">
        <div className="flex items-center gap-2.5 text-sm">
          <span className="font-semibold text-white">{result.language}</span>
          <span className="text-slate-600">•</span>
          <span className="text-xs text-slate-300">
            {allIssues.length === 0 ? 'No issues reported' : `${allIssues.length} issue${allIssues.length === 1 ? '' : 's'} found`}
          </span>
        </div>

        {hasFix ? (
          <span className="inline-flex items-center gap-1 rounded-full border border-emerald-500/30 bg-emerald-500/10 px-2.5 py-0.5 text-[11px] font-medium text-emerald-300">
            <CheckCircle2 className="h-3 w-3" />
            {fixApplied ? 'Fix applied' : 'Fix ready'}
            {typeof fixedCount === 'number' ? ` (${fixedCount} fixed)` : ''}
          </span>
        ) : result.ai_status === 'not_configured' ? (
          <span className="rounded-full border border-amber-500/30 bg-amber-500/10 px-2.5 py-0.5 text-[11px] font-medium text-amber-200">
            AI not configured
          </span>
        ) : null}
      </div>

      {/* Clean Single-Scroll Body */}
      <div className="flex-1 space-y-4 overflow-y-auto p-4">
        {/* Meaningful API error (only shown when AI failed or isn't configured) */}
        {result.ai_error && (
          <div className="flex items-start gap-2 rounded-md border border-amber-500/30 bg-amber-500/10 p-3 text-xs text-amber-200">
            <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-amber-400" />
            <span>{result.ai_error}</span>
          </div>
        )}

        {/* Corrected Code Section (prominent after Analyze & Fix) */}
        {hasFix && (
          <section className="space-y-2.5 rounded-lg border border-blue-500/30 bg-[#0d1422] p-3.5">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h3 className="text-xs font-semibold uppercase tracking-wider text-blue-300">
                Corrected Code
              </h3>
              {verification && (
                <span className="text-[11px] text-slate-300">
                  Before: {verification.issues_before} → After: {verification.issues_after}
                </span>
              )}
            </div>

            {result.change_summary.length > 0 && (
              <ul className="list-inside list-disc space-y-0.5 text-xs text-slate-300">
                {result.change_summary.slice(0, 6).map((c, i) => (
                  <li key={i}>{c}</li>
                ))}
              </ul>
            )}

            <pre className="max-h-56 overflow-auto rounded-md border border-slate-800 bg-[#090d14] p-3 font-mono text-xs leading-relaxed text-slate-100">
              <code>{result.corrected_code}</code>
            </pre>

            <div className="flex flex-wrap gap-2">
              {onApplyFix && (
                <button
                  type="button"
                  onClick={() => onApplyFix(result.corrected_code!)}
                  className="cg-btn-primary text-xs"
                >
                  <Check className="h-3.5 w-3.5" />
                  Apply Fix
                </button>
              )}
              <button type="button" onClick={onOpenDiff} className="cg-btn-secondary text-xs">
                <GitCompare className="h-3.5 w-3.5" />
                Compare
              </button>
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
              {onVerifyFix && (
                <button
                  type="button"
                  onClick={onVerifyFix}
                  disabled={verifying}
                  className="cg-btn-secondary text-xs"
                >
                  {verifying ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <ShieldCheck className="h-3.5 w-3.5" />}
                  Verify
                </button>
              )}
              {hasOriginalSnapshot && onRestoreOriginal && (
                <button type="button" onClick={onRestoreOriginal} className="cg-btn-secondary text-xs">
                  <RotateCcw className="h-3.5 w-3.5" />
                  Restore Original
                </button>
              )}
            </div>

            {verification && (
              <p className="text-[11px] text-slate-400">{verification.summary}</p>
            )}
          </section>
        )}

        {/* Analysis Results List */}
        <section className="space-y-2.5">
          <div className="flex items-center justify-between">
            <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-400">
              Analysis Results
            </h3>
            {!hasFix && allIssues.length > 0 && onFixAll && (
              <button
                type="button"
                onClick={onFixAll}
                disabled={fixing}
                className="inline-flex items-center gap-1 rounded px-2 py-1 text-xs font-medium text-blue-400 hover:bg-blue-500/10 disabled:opacity-50"
              >
                {fixing ? <Loader2 className="h-3 w-3 animate-spin" /> : <Wrench className="h-3 w-3" />}
                Generate Fix
              </button>
            )}
          </div>

          {allIssues.length === 0 ? (
            <div className="flex flex-col items-center justify-center rounded-md border border-dashed border-slate-800 py-8 text-center">
              <CheckCircle2 className="mb-1.5 h-5 w-5 text-emerald-500/80" />
              <p className="text-xs text-slate-300">No issues reported by the checks that ran.</p>
            </div>
          ) : (
            <div className="space-y-2">
              {allIssues.map((issue) => (
                <div
                  key={`${issue.id}-${issue.line_number ?? 'g'}`}
                  onClick={() => issue.line_number && onJumpToLine(issue.line_number)}
                  className={`rounded-md border border-slate-800 bg-[#0d131d] p-3 transition-colors ${
                    issue.line_number ? 'cursor-pointer hover:border-blue-500/50' : ''
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <SeverityBadge level={issue.severity} />
                    {issue.line_number && (
                      <span className="font-mono text-[11px] text-blue-400">
                        Line {issue.line_number}
                      </span>
                    )}
                  </div>
                  <h4 className="mt-1.5 text-sm font-medium text-white">{issue.title}</h4>
                  <p className="mt-0.5 text-xs leading-relaxed text-slate-400">{issue.description}</p>
                  <p className="mt-1.5 text-xs text-slate-300">
                    <span className="font-medium text-blue-400">Suggested fix: </span>
                    {issue.recommendation}
                  </p>
                </div>
              ))}
            </div>
          )}
        </section>
      </div>
    </div>
  );
}

export const ResultsPanel = memo(ResultsPanelInner);
