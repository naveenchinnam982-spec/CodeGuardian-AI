import type { RiskLevel, SeverityLevel } from '../types/api';

const SEVERITY_STYLES: Record<SeverityLevel | RiskLevel, string> = {
  Critical: 'border-red-500/40 bg-red-500/15 text-red-300',
  High: 'border-orange-500/40 bg-orange-500/15 text-orange-300',
  Medium: 'border-yellow-500/40 bg-yellow-500/15 text-yellow-200',
  Low: 'border-sky-500/40 bg-sky-500/15 text-sky-300',
  Minimal: 'border-emerald-500/40 bg-emerald-500/15 text-emerald-300',
  Informational: 'border-slate-500/40 bg-slate-500/15 text-slate-300',
  Unknown: 'border-slate-600/40 bg-slate-600/15 text-slate-300',
};

export function SeverityBadge({ level }: { level: SeverityLevel | RiskLevel | string }) {
  const style = SEVERITY_STYLES[level as SeverityLevel | RiskLevel] || SEVERITY_STYLES.Informational;
  return (
    <span className={`inline-flex items-center rounded-md border px-2 py-0.5 text-xs font-medium ${style}`}>
      {level}
    </span>
  );
}

export function VerificationBadge({ verification }: { verification: string }) {
  const isConfirmed = verification === 'Confirmed static analysis';
  const isSuggestion = verification === 'Informational suggestion';
  const classes = isConfirmed
    ? 'border-cyan-500/40 bg-cyan-500/10 text-cyan-300'
    : isSuggestion
      ? 'border-slate-600/60 bg-slate-700/30 text-slate-300'
      : 'border-indigo-400/40 bg-indigo-500/15 text-indigo-200';

  return (
    <span className={`inline-flex items-center rounded-md border px-2 py-0.5 text-[11px] font-medium ${classes}`}>
      {verification}
    </span>
  );
}
