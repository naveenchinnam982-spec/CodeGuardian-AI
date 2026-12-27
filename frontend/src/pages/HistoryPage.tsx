import { AlertTriangle, Eraser, ExternalLink, History, Loader2, Search, Trash2 } from 'lucide-react';
import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { SeverityBadge } from '../components/SeverityBadge';
import { api } from '../services/api';
import { SUPPORTED_LANGUAGES, type HistorySummaryItem } from '../types/api';

export function HistoryPage() {
  const [items, setItems] = useState<HistorySummaryItem[]>([]);
  const [total, setTotal] = useState(0);
  const [search, setSearch] = useState('');
  const [language, setLanguage] = useState('All');
  const [severity, setSeverity] = useState('All');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [confirmClear, setConfirmClear] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const res = await api.listHistory({ search: search.trim() || undefined, language, severity });
      setItems(res.items);
      setTotal(res.total);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load analysis history.');
    } finally {
      setLoading(false);
    }
  }, [search, language, severity]);

  useEffect(() => {
    const t = setTimeout(load, 200);
    return () => clearTimeout(t);
  }, [load]);

  const handleDelete = async (id: string) => {
    try {
      await api.deleteAnalysis(id);
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to delete analysis.');
    }
  };

  const handleDeleteSource = async (id: string) => {
    try {
      await api.deleteSourceCode(id);
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to delete stored source code.');
    }
  };

  const handleClearAll = async () => {
    try {
      await api.deleteAllHistory();
      setConfirmClear(false);
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to clear history.');
    }
  };

  return (
    <div className="space-y-5">
      <div className="cg-panel flex flex-wrap items-center justify-between gap-4 p-5">
        <div className="flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-sky-500/15 text-sky-400">
            <History className="h-5 w-5" />
          </div>
          <div>
            <h2 className="text-lg font-semibold text-white">Analysis History</h2>
            <p className="text-xs text-slate-400">
              {total} persisted record(s). Source code is only stored if you explicitly opt in.
            </p>
          </div>
        </div>
        {total > 0 && (
          <button
            onClick={() => setConfirmClear(true)}
            className="inline-flex items-center gap-2 rounded-lg border border-red-500/30 bg-red-500/10 px-3.5 py-2 text-xs font-medium text-red-300 transition hover:bg-red-500/20"
          >
            <Trash2 className="h-3.5 w-3.5" />
            Delete All History
          </button>
        )}
      </div>

      {/* Filters */}
      <div className="cg-panel grid gap-3 p-4 md:grid-cols-12">
        <div className="relative md:col-span-6">
          <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-500" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search by filename, summary, or language..."
            className="cg-input pl-9"
          />
        </div>
        <div className="md:col-span-3">
          <select value={language} onChange={(e) => setLanguage(e.target.value)} className="cg-input">
            <option value="All">All Languages</option>
            {SUPPORTED_LANGUAGES.map((l) => (
              <option key={l} value={l}>
                {l}
              </option>
            ))}
          </select>
        </div>
        <div className="md:col-span-3">
          <select value={severity} onChange={(e) => setSeverity(e.target.value)} className="cg-input">
            <option value="All">All Risk Levels</option>
            <option value="Critical">Critical</option>
            <option value="High">High</option>
            <option value="Medium">Medium</option>
            <option value="Low">Low</option>
            <option value="Minimal">Minimal</option>
          </select>
        </div>
      </div>

      {error && (
        <div className="rounded-lg border border-red-500/30 bg-red-500/10 p-3 text-xs text-red-200">{error}</div>
      )}

      {loading ? (
        <div className="flex h-48 items-center justify-center gap-2 text-sm text-slate-400">
          <Loader2 className="h-5 w-5 animate-spin text-sky-400" />
          Loading history...
        </div>
      ) : items.length === 0 ? (
        <div className="cg-panel flex flex-col items-center justify-center py-14 text-center">
          <History className="mb-2 h-8 w-8 text-slate-600" />
          <p className="text-sm font-medium text-slate-300">No Matching Analysis Records</p>
          <p className="mt-1 text-xs text-slate-500">Run an analysis to build your history.</p>
        </div>
      ) : (
        <div className="cg-panel overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-slate-800 bg-navy-950/60 text-slate-400">
                <th className="px-4 py-3 font-medium">File / Target</th>
                <th className="px-4 py-3 font-medium">Language</th>
                <th className="px-4 py-3 font-medium">Mode</th>
                <th className="px-4 py-3 font-medium">Score</th>
                <th className="px-4 py-3 font-medium">Risk</th>
                <th className="px-4 py-3 font-medium">Issues</th>
                <th className="px-4 py-3 font-medium">Date</th>
                <th className="px-4 py-3 text-right font-medium">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/70">
              {items.map((item) => (
                <tr key={item.id} className="hover:bg-navy-850/50">
                  <td className="max-w-xs px-4 py-3">
                    <Link
                      to={`/analyze?id=${item.id}`}
                      className="block truncate font-medium text-white hover:text-sky-400"
                    >
                      {item.filename}
                    </Link>
                    <span className="text-[11px] text-slate-500">
                      {item.source_type} &bull; {item.source_stored ? 'source saved' : 'source not stored'}
                    </span>
                  </td>
                  <td className="px-4 py-3 text-slate-300">{item.language}</td>
                  <td className="px-4 py-3 capitalize text-slate-400">{item.analysis_mode}</td>
                  <td className="px-4 py-3 font-mono text-white">{item.quality_score}</td>
                  <td className="px-4 py-3">
                    <SeverityBadge level={item.risk_level} />
                  </td>
                  <td className="px-4 py-3 font-mono text-slate-300">{item.total_issues}</td>
                  <td className="whitespace-nowrap px-4 py-3 text-slate-400">
                    {new Date(item.created_at).toLocaleString()}
                  </td>
                  <td className="px-4 py-3 text-right">
                    <div className="inline-flex items-center gap-2">
                      <Link
                        to={`/analyze?id=${item.id}`}
                        className="rounded p-1.5 text-slate-400 hover:bg-navy-800 hover:text-sky-400"
                        title="Open analysis"
                      >
                        <ExternalLink className="h-4 w-4" />
                      </Link>
                      {item.source_stored && (
                        <button
                          onClick={() => handleDeleteSource(item.id)}
                          className="rounded p-1.5 text-slate-400 hover:bg-navy-800 hover:text-amber-300"
                          title="Delete stored source code only"
                        >
                          <Eraser className="h-4 w-4" />
                        </button>
                      )}
                      <button
                        onClick={() => handleDelete(item.id)}
                        className="rounded p-1.5 text-slate-400 hover:bg-navy-800 hover:text-red-400"
                        title="Delete record"
                      >
                        <Trash2 className="h-4 w-4" />
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {/* Confirmation Modal */}
      {confirmClear && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/80 p-4 backdrop-blur-sm">
          <div className="cg-panel w-full max-w-md border-red-500/40 bg-navy-900 p-6 shadow-2xl">
            <div className="flex items-start gap-3">
              <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-red-400" />
              <div>
                <h3 className="text-base font-semibold text-white">Delete All Analysis History?</h3>
                <p className="mt-1 text-xs text-slate-400">
                  This permanently removes all {total} analysis records and any stored source code from the database.
                  This action cannot be undone.
                </p>
              </div>
            </div>
            <div className="mt-5 flex justify-end gap-2">
              <button onClick={() => setConfirmClear(false)} className="cg-btn-secondary text-xs">
                Cancel
              </button>
              <button
                onClick={handleClearAll}
                className="rounded-lg bg-red-600 px-4 py-2 text-xs font-medium text-white hover:bg-red-500"
              >
                Confirm Delete All
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
