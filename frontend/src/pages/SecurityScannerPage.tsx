import { ExternalLink, Loader2, ShieldAlert, ShieldCheck } from 'lucide-react';
import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { SeverityBadge, VerificationBadge } from '../components/SeverityBadge';
import { api } from '../services/api';
import type { CodeIssue } from '../types/api';

const SEVERITIES = ['Critical', 'High', 'Medium', 'Low', 'Informational'] as const;

export function SecurityScannerPage() {
  const [findings, setFindings] = useState<CodeIssue[]>([]);
  const [loading, setLoading] = useState(true);
  const [selectedSev, setSelectedSev] = useState<string>('All');
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .dashboardStats()
      .then((stats) => {
        setFindings(stats.latest_security_findings);
        setError(null);
      })
      .catch((err) => setError(err instanceof Error ? err.message : 'Failed to load security findings.'))
      .finally(() => setLoading(false));
  }, []);

  const counts = SEVERITIES.reduce<Record<string, number>>((acc, sev) => {
    acc[sev] = findings.filter((f) => f.severity === sev).length;
    return acc;
  }, {});

  const filtered = selectedSev === 'All' ? findings : findings.filter((f) => f.severity === selectedSev);

  return (
    <div className="space-y-6">
      <div className="cg-panel flex flex-wrap items-center justify-between gap-4 p-6">
        <div className="flex items-start gap-3">
          <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-red-500/15 text-red-400">
            <ShieldAlert className="h-5 w-5" />
          </div>
          <div>
            <h2 className="text-lg font-semibold text-white">Security Vulnerability Dashboard</h2>
            <p className="mt-1 text-xs text-slate-400">
              Aggregated security findings from actual database scan records. Confirmed static checks and
              AI-identified potential issues are labeled separately.
            </p>
          </div>
        </div>
        <Link to="/analyze" className="cg-btn-primary text-xs">
          Run New Security Scan
        </Link>
      </div>

      {/* Severity Counts */}
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-5">
        {SEVERITIES.map((sev) => {
          const active = selectedSev === sev;
          return (
            <button
              key={sev}
              onClick={() => setSelectedSev(active ? 'All' : sev)}
              className={`cg-panel p-4 text-left transition ${
                active ? 'border-sky-500/60 bg-sky-500/10' : 'hover:border-slate-700'
              }`}
            >
              <SeverityBadge level={sev} />
              <p className="mt-3 text-2xl font-bold text-white">{counts[sev] || 0}</p>
            </button>
          );
        })}
      </div>

      {loading ? (
        <div className="flex h-48 items-center justify-center gap-2 text-sm text-slate-400">
          <Loader2 className="h-5 w-5 animate-spin text-sky-400" />
          Loading security findings...
        </div>
      ) : error ? (
        <div className="cg-panel border-red-500/30 bg-red-500/10 p-4 text-xs text-red-200">{error}</div>
      ) : filtered.length === 0 ? (
        <div className="cg-panel flex flex-col items-center justify-center py-14 text-center">
          <ShieldCheck className="mb-3 h-10 w-10 text-emerald-400/70" />
          <h3 className="text-base font-semibold text-white">No Security Findings in View</h3>
          <p className="mt-1 max-w-md text-xs text-slate-400">
            {selectedSev === 'All'
              ? 'Run a security analysis in Analyze Code to inspect code for vulnerabilities, hardcoded secrets, and unsafe patterns.'
              : `No ${selectedSev} severity security findings were recorded.`}
          </p>
        </div>
      ) : (
        <div className="space-y-3">
          {filtered.map((item, idx) => (
            <div key={`${item.id}-${idx}`} className="cg-panel p-5">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex flex-wrap items-center gap-2">
                  <SeverityBadge level={item.severity} />
                  <VerificationBadge verification={item.verification} />
                  {item.tool && (
                    <span className="rounded bg-slate-800 px-1.5 py-0.5 text-[11px] font-mono text-slate-300">
                      {item.tool}
                    </span>
                  )}
                </div>
                <span className="font-mono text-xs text-sky-400">
                  {item.file_path || 'Unknown file'}
                  {item.line_number ? ` : Line ${item.line_number}` : ''}
                </span>
              </div>

              <h3 className="mt-2.5 text-sm font-semibold text-white">{item.title}</h3>
              <p className="mt-1 text-xs leading-relaxed text-slate-300">{item.description}</p>
              <div className="mt-3 grid gap-2 rounded-lg border border-slate-800 bg-navy-950/60 p-3 text-xs">
                <p>
                  <span className="font-semibold text-slate-400">Risk: </span>
                  <span className="text-slate-300">{item.impact}</span>
                </p>
                <p>
                  <span className="font-semibold text-sky-400">Remediation: </span>
                  <span className="text-slate-200">{item.recommendation}</span>
                </p>
              </div>
              {item.reference_url && (
                <a
                  href={item.reference_url}
                  target="_blank"
                  rel="noreferrer"
                  className="mt-2.5 inline-flex items-center gap-1 text-xs text-sky-400 hover:underline"
                >
                  Security Guidance <ExternalLink className="h-3 w-3" />
                </a>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
