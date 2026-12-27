import { Code2, ExternalLink, Globe, Loader2, Trash2 } from 'lucide-react';
import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { SeverityBadge } from '../components/SeverityBadge';
import { api } from '../services/api';
import type { HistorySummaryItem, WebsiteScanSummary } from '../types/api';

type HistoryView = 'website' | 'code';

export function HistoryPage() {
  const [view, setView] = useState<HistoryView>('website');
  const [websiteScans, setWebsiteScans] = useState<WebsiteScanSummary[]>([]);
  const [codeItems, setCodeItems] = useState<HistorySummaryItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadAll = useCallback(async () => {
    setLoading(true);
    try {
      const [web, code] = await Promise.all([api.listWebsiteHistory(), api.listHistory()]);
      setWebsiteScans(web.items);
      setCodeItems(code.items);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to load scan history.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const deleteWebsite = async (id: string) => {
    try {
      await api.deleteWebsiteScan(id);
      setWebsiteScans((prev) => prev.filter((s) => s.id !== id));
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to delete website scan.');
    }
  };

  const deleteCode = async (id: string) => {
    try {
      await api.deleteAnalysis(id);
      setCodeItems((prev) => prev.filter((c) => c.id !== id));
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to delete code analysis.');
    }
  };

  return (
    <div className="mx-auto max-w-6xl space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-lg font-semibold text-white">Scan History</h1>
          <p className="text-xs text-slate-400">Review past website scans and code analyses, or delete stored records.</p>
        </div>

        <div className="flex gap-1 rounded-md border border-slate-800 bg-[#0d131d] p-1">
          <button
            type="button"
            onClick={() => setView('website')}
            className={`inline-flex items-center gap-1.5 rounded px-3 py-1.5 text-xs font-medium ${
              view === 'website' ? 'bg-blue-600/20 text-blue-300' : 'text-slate-400 hover:text-white'
            }`}
          >
            <Globe className="h-3.5 w-3.5" />
            Websites ({websiteScans.length})
          </button>
          <button
            type="button"
            onClick={() => setView('code')}
            className={`inline-flex items-center gap-1.5 rounded px-3 py-1.5 text-xs font-medium ${
              view === 'code' ? 'bg-blue-600/20 text-blue-300' : 'text-slate-400 hover:text-white'
            }`}
          >
            <Code2 className="h-3.5 w-3.5" />
            Code ({codeItems.length})
          </button>
        </div>
      </div>

      {error && (
        <div className="rounded-md border border-red-500/30 bg-red-500/10 p-3 text-xs text-red-200">{error}</div>
      )}

      {loading ? (
        <div className="flex h-44 items-center justify-center gap-2 text-xs text-slate-400">
          <Loader2 className="h-4 w-4 animate-spin text-blue-400" />
          Loading scan history...
        </div>
      ) : view === 'website' ? (
        websiteScans.length === 0 ? (
          <div className="cg-panel py-12 text-center text-xs text-slate-400">
            No website scans yet. Start a scan in <Link to="/" className="text-blue-400 hover:underline">Website Scanner</Link>.
          </div>
        ) : (
          <div className="cg-panel overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-slate-800 bg-[#0d131d] text-slate-400">
                  <th className="px-4 py-3 font-medium">Website URL</th>
                  <th className="px-4 py-3 font-medium">Status</th>
                  <th className="px-4 py-3 font-medium">Findings</th>
                  <th className="px-4 py-3 font-medium">Severity</th>
                  <th className="px-4 py-3 font-medium">Date</th>
                  <th className="px-4 py-3 text-right font-medium">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/70">
                {websiteScans.map((s) => (
                  <tr key={s.id} className="hover:bg-slate-800/30">
                    <td className="max-w-xs truncate px-4 py-3 font-medium text-white">{s.url}</td>
                    <td className="px-4 py-3 capitalize text-slate-300">{s.status}</td>
                    <td className="px-4 py-3 font-mono text-slate-200">{s.total_findings}</td>
                    <td className="px-4 py-3 text-slate-400">
                      C:{s.critical_count} H:{s.high_count} M:{s.medium_count} L:{s.low_count}
                    </td>
                    <td className="whitespace-nowrap px-4 py-3 text-slate-400">
                      {new Date(s.created_at).toLocaleString()}
                    </td>
                    <td className="px-4 py-3 text-right">
                      <div className="inline-flex items-center gap-2">
                        <Link to={`/?scan=${s.id}`} className="text-blue-400 hover:underline">
                          View Results
                        </Link>
                        <button
                          type="button"
                          onClick={() => deleteWebsite(s.id)}
                          className="rounded p-1 text-slate-400 hover:bg-slate-800 hover:text-red-400"
                          aria-label="Delete scan"
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )
      ) : codeItems.length === 0 ? (
        <div className="cg-panel py-12 text-center text-xs text-slate-400">
          No code analyses yet. Run one in <Link to="/analyzer" className="text-blue-400 hover:underline">Code Analyzer</Link>.
        </div>
      ) : (
        <div className="cg-panel overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-slate-800 bg-[#0d131d] text-slate-400">
                <th className="px-4 py-3 font-medium">File / Target</th>
                <th className="px-4 py-3 font-medium">Language</th>
                <th className="px-4 py-3 font-medium">Risk</th>
                <th className="px-4 py-3 font-medium">Issues</th>
                <th className="px-4 py-3 font-medium">Date</th>
                <th className="px-4 py-3 text-right font-medium">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/70">
              {codeItems.map((item) => (
                <tr key={item.id} className="hover:bg-slate-800/30">
                  <td className="max-w-xs truncate px-4 py-3 font-medium text-white">{item.filename}</td>
                  <td className="px-4 py-3 text-slate-300">{item.language}</td>
                  <td className="px-4 py-3">
                    <SeverityBadge level={item.risk_level} />
                  </td>
                  <td className="px-4 py-3 font-mono text-slate-200">{item.total_issues}</td>
                  <td className="whitespace-nowrap px-4 py-3 text-slate-400">
                    {new Date(item.created_at).toLocaleString()}
                  </td>
                  <td className="px-4 py-3 text-right">
                    <div className="inline-flex items-center gap-2">
                      <Link
                        to={`/analyzer?id=${item.id}`}
                        className="rounded p-1 text-slate-400 hover:bg-slate-800 hover:text-blue-400"
                        title="Open in Code Analyzer"
                      >
                        <ExternalLink className="h-3.5 w-3.5" />
                      </Link>
                      <button
                        type="button"
                        onClick={() => deleteCode(item.id)}
                        className="rounded p-1 text-slate-400 hover:bg-slate-800 hover:text-red-400"
                        aria-label="Delete analysis"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
