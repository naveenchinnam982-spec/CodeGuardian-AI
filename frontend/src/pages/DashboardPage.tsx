import {
  Activity,
  ArrowRight,
  Bug,
  Code2,
  FolderGit2,
  Loader2,
  ShieldAlert,
  ShieldCheck,
} from 'lucide-react';
import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { SeverityBadge } from '../components/SeverityBadge';
import { useAppStatus } from '../hooks/useAppStatus';
import { api } from '../services/api';
import type { DashboardStats } from '../types/api';

const SEV_COLORS: Record<string, string> = {
  Critical: '#ef4444',
  High: '#f97316',
  Medium: '#eab308',
  Low: '#38bdf8',
  Informational: '#64748b',
};

export function DashboardPage() {
  const { aiStatus } = useAppStatus();
  const [stats, setStats] = useState<DashboardStats | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setLoading(true);
    api
      .dashboardStats()
      .then((data) => {
        setStats(data);
        setError(null);
      })
      .catch((err) => setError(err instanceof Error ? err.message : 'Failed to load dashboard metrics.'))
      .finally(() => setLoading(false));
  }, []);

  if (loading) {
    return (
      <div className="flex h-72 items-center justify-center gap-2 text-sm text-slate-400">
        <Loader2 className="h-5 w-5 animate-spin text-sky-400" />
        Loading real-time metrics from database...
      </div>
    );
  }

  if (error) {
    return (
      <div className="cg-panel border-red-500/30 bg-red-500/10 p-6 text-sm text-red-200">
        <p className="font-semibold">Unable to Load Dashboard</p>
        <p className="mt-1 text-xs text-red-200/80">{error}</p>
      </div>
    );
  }

  const isEmpty = !stats || stats.total_analyses === 0;

  return (
    <div className="space-y-6">
      {/* Header Banner */}
      <div className="cg-panel flex flex-col justify-between gap-4 p-6 md:flex-row md:items-center">
        <div>
          <p className="text-xs font-medium uppercase tracking-wider text-sky-400">CodeGuardian AI</p>
          <h2 className="mt-1 text-2xl font-bold tracking-tight text-white">
            Write Better Code. Detect Bugs. Build Secure Software.
          </h2>
          <p className="mt-1 max-w-2xl text-sm text-slate-400">
            All metrics below are computed directly from persisted analysis records.
            {aiStatus && !aiStatus.configured && (
              <span className="ml-1 text-amber-300">
                Gemini AI is not configured yet — local static analysis is active.
              </span>
            )}
          </p>
        </div>
        <div className="flex flex-wrap gap-2.5">
          <Link to="/analyze" className="cg-btn-primary">
            <Code2 className="h-4 w-4" />
            Analyze Code
          </Link>
          <Link to="/repository" className="cg-btn-secondary">
            <FolderGit2 className="h-4 w-4" />
            Scan Repository
          </Link>
        </div>
      </div>

      {/* KPI Cards */}
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <div className="cg-panel p-5">
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium text-slate-400">Total Code Analyses</span>
            <Activity className="h-4 w-4 text-sky-400" />
          </div>
          <p className="mt-3 text-3xl font-bold text-white">{stats?.total_analyses ?? 0}</p>
          <p className="mt-1 text-xs text-slate-500">Persisted scan records</p>
        </div>

        <div className="cg-panel p-5">
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium text-slate-400">Total Bugs Detected</span>
            <Bug className="h-4 w-4 text-yellow-400" />
          </div>
          <p className="mt-3 text-3xl font-bold text-white">{stats?.total_bugs ?? 0}</p>
          <p className="mt-1 text-xs text-slate-500">Across all analyzed files</p>
        </div>

        <div className="cg-panel p-5">
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium text-slate-400">Critical Security Issues</span>
            <ShieldAlert className="h-4 w-4 text-red-400" />
          </div>
          <p className="mt-3 text-3xl font-bold text-white">{stats?.critical_security_issues ?? 0}</p>
          <p className="mt-1 text-xs text-slate-500">
            {stats?.total_security_issues ?? 0} total security findings
          </p>
        </div>

        <div className="cg-panel p-5">
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium text-slate-400">Avg Quality Score</span>
            <ShieldCheck className="h-4 w-4 text-emerald-400" />
          </div>
          <p className="mt-3 text-3xl font-bold text-white">
            {stats?.average_quality_score !== null && stats?.average_quality_score !== undefined
              ? `${stats.average_quality_score}`
              : '—'}
            {stats?.average_quality_score !== null && stats?.average_quality_score !== undefined && (
              <span className="text-base font-normal text-slate-500">/100</span>
            )}
          </p>
          <p className="mt-1 text-xs text-slate-500">
            {isEmpty ? 'No analyses yet' : 'Mean score across scans'}
          </p>
        </div>
      </div>

      {isEmpty ? (
        <div className="cg-panel flex flex-col items-center justify-center px-6 py-16 text-center">
          <div className="mb-4 flex h-14 w-14 items-center justify-center rounded-2xl bg-sky-500/10 text-sky-400 ring-1 ring-sky-500/30">
            <Code2 className="h-7 w-7" />
          </div>
          <h3 className="text-lg font-semibold text-white">No Analysis History Yet</h3>
          <p className="mt-2 max-w-md text-sm text-slate-400">
            Submit your first source file, paste a snippet, upload a ZIP project, or inspect a public GitHub
            repository to populate live charts and security telemetry.
          </p>
          <div className="mt-6 flex flex-wrap justify-center gap-3">
            <Link to="/analyze" className="cg-btn-primary">
              Start First Code Analysis
              <ArrowRight className="h-4 w-4" />
            </Link>
            <Link to="/settings" className="cg-btn-secondary">
              Check AI Configuration
            </Link>
          </div>
        </div>
      ) : (
        <>
          {/* Charts Row */}
          <div className="grid gap-4 lg:grid-cols-3">
            <div className="cg-panel p-5 lg:col-span-2">
              <h3 className="text-sm font-semibold text-white">Analysis Activity</h3>
              <p className="text-xs text-slate-400">Analyses and issues detected over recent days</p>
              <div className="mt-4 h-60 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <AreaChart data={stats.activity_timeline}>
                    <defs>
                      <linearGradient id="cgBlue" x1="0" y1="0" x2="0" y2="1">
                        <stop offset="5%" stopColor="#38bdf8" stopOpacity={0.35} />
                        <stop offset="95%" stopColor="#38bdf8" stopOpacity={0} />
                      </linearGradient>
                    </defs>
                    <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                    <XAxis dataKey="date" stroke="#64748b" fontSize={11} />
                    <YAxis stroke="#64748b" fontSize={11} allowDecimals={false} />
                    <Tooltip
                      contentStyle={{ background: '#0c162d', border: '1px solid #334155', borderRadius: 8, fontSize: 12 }}
                    />
                    <Area type="monotone" dataKey="analyses" stroke="#38bdf8" fill="url(#cgBlue)" name="Analyses" />
                    <Area type="monotone" dataKey="issues" stroke="#22d3ee" fill="transparent" name="Issues" />
                  </AreaChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="cg-panel p-5">
              <h3 className="text-sm font-semibold text-white">Issue Severity Distribution</h3>
              <p className="text-xs text-slate-400">Breakdown by finding severity</p>
              <div className="mt-4 h-60 w-full">
                {stats.severity_distribution.length === 0 ? (
                  <div className="flex h-full items-center justify-center text-xs text-slate-500">
                    No issues detected yet.
                  </div>
                ) : (
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={stats.severity_distribution} layout="vertical" margin={{ left: 10 }}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                      <XAxis type="number" stroke="#64748b" fontSize={11} allowDecimals={false} />
                      <YAxis dataKey="name" type="category" stroke="#94a3b8" fontSize={11} width={86} />
                      <Tooltip
                        contentStyle={{ background: '#0c162d', border: '1px solid #334155', borderRadius: 8, fontSize: 12 }}
                      />
                      <Bar dataKey="count" radius={[0, 4, 4, 0]}>
                        {stats.severity_distribution.map((entry) => (
                          <Cell key={entry.name} fill={SEV_COLORS[entry.name] || '#38bdf8'} />
                        ))}
                      </Bar>
                    </BarChart>
                  </ResponsiveContainer>
                )}
              </div>
            </div>
          </div>

          <div className="grid gap-4 lg:grid-cols-3">
            {/* Language distribution */}
            <div className="cg-panel p-5">
              <h3 className="text-sm font-semibold text-white">Language Distribution</h3>
              <p className="text-xs text-slate-400">Analyzed files by language</p>
              <div className="mt-4 space-y-3">
                {stats.language_distribution.map((lang) => {
                  const pct = Math.round((lang.count / stats.total_analyses) * 100);
                  return (
                    <div key={lang.name}>
                      <div className="mb-1 flex justify-between text-xs">
                        <span className="font-medium text-slate-200">{lang.name}</span>
                        <span className="text-slate-400">
                          {lang.count} ({pct}%)
                        </span>
                      </div>
                      <div className="h-2 w-full overflow-hidden rounded-full bg-navy-800">
                        <div className="h-full rounded-full bg-sky-400" style={{ width: `${pct}%` }} />
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>

            {/* Recent Analysis History */}
            <div className="cg-panel p-5 lg:col-span-2">
              <div className="mb-4 flex items-center justify-between">
                <div>
                  <h3 className="text-sm font-semibold text-white">Recent Analysis Results</h3>
                  <p className="text-xs text-slate-400">Latest scans persisted in your database</p>
                </div>
                <Link to="/history" className="text-xs font-medium text-sky-400 hover:underline">
                  View all history
                </Link>
              </div>
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead>
                    <tr className="border-b border-slate-800 text-slate-400">
                      <th className="pb-2.5 pr-4 font-medium">Target</th>
                      <th className="pb-2.5 pr-4 font-medium">Language</th>
                      <th className="pb-2.5 pr-4 font-medium">Mode</th>
                      <th className="pb-2.5 pr-4 font-medium">Score</th>
                      <th className="pb-2.5 pr-4 font-medium">Risk</th>
                      <th className="pb-2.5 font-medium">Issues</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-800/70">
                    {stats.recent_analyses.map((item) => (
                      <tr key={item.id} className="hover:bg-navy-850/60">
                        <td className="py-2.5 pr-4 font-medium text-slate-200">
                          <Link to={`/analyze?id=${item.id}`} className="hover:text-sky-400">
                            {item.filename}
                          </Link>
                        </td>
                        <td className="py-2.5 pr-4 text-slate-400">{item.language}</td>
                        <td className="py-2.5 pr-4 capitalize text-slate-400">{item.analysis_mode}</td>
                        <td className="py-2.5 pr-4 font-mono text-white">{item.quality_score}</td>
                        <td className="py-2.5 pr-4">
                          <SeverityBadge level={item.risk_level} />
                        </td>
                        <td className="py-2.5 font-mono text-slate-300">{item.total_issues}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
