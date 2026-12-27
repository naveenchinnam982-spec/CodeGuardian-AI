import { Download, FileBarChart2, FileJson, FileText, Loader2 } from 'lucide-react';
import { useEffect, useState } from 'react';
import { SeverityBadge } from '../components/SeverityBadge';
import { api, triggerDownload } from '../services/api';
import type { HistorySummaryItem } from '../types/api';

export function ReportsPage() {
  const [items, setItems] = useState<HistorySummaryItem[]>([]);
  const [selectedId, setSelectedId] = useState<string>('');
  const [preview, setPreview] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [exporting, setExporting] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .listHistory()
      .then((res) => {
        setItems(res.items);
        if (res.items.length > 0) setSelectedId(res.items[0].id);
      })
      .catch((err) => setError(err instanceof Error ? err.message : 'Failed to load analyses.'))
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => {
    if (!selectedId) {
      setPreview(null);
      return;
    }
    api
      .downloadReport('markdown', { analysis_id: selectedId })
      .then(({ blob }) => blob.text())
      .then(setPreview)
      .catch(() => setPreview(null));
  }, [selectedId]);

  const handleExport = async (format: 'pdf' | 'json' | 'markdown') => {
    if (!selectedId) return;
    setExporting(format);
    setError(null);
    try {
      const { blob, filename } = await api.downloadReport(format, { analysis_id: selectedId });
      triggerDownload(blob, filename);
    } catch (err) {
      setError(err instanceof Error ? err.message : `Failed to generate ${format.toUpperCase()} report.`);
    } finally {
      setExporting(null);
    }
  };

  const selected = items.find((i) => i.id === selectedId);

  return (
    <div className="space-y-6">
      <div className="cg-panel flex flex-wrap items-center justify-between gap-4 p-6">
        <div className="flex items-start gap-3">
          <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-sky-500/15 text-sky-400">
            <FileBarChart2 className="h-5 w-5" />
          </div>
          <div>
            <h2 className="text-lg font-semibold text-white">Report Generation</h2>
            <p className="mt-1 text-xs text-slate-400">
              Export real analysis records as structured PDF, Markdown, or JSON reports containing findings, scores, and
              recommendations.
            </p>
          </div>
        </div>
      </div>

      {error && (
        <div className="rounded-lg border border-red-500/30 bg-red-500/10 p-3 text-xs text-red-200">{error}</div>
      )}

      {loading ? (
        <div className="flex h-48 items-center justify-center gap-2 text-sm text-slate-400">
          <Loader2 className="h-5 w-5 animate-spin text-sky-400" />
          Loading analysis records...
        </div>
      ) : items.length === 0 ? (
        <div className="cg-panel flex flex-col items-center justify-center py-14 text-center">
          <FileBarChart2 className="mb-2 h-8 w-8 text-slate-600" />
          <p className="text-sm font-medium text-slate-300">No Reports Available Yet</p>
          <p className="mt-1 text-xs text-slate-500">Complete a code analysis first to export PDF, JSON, or Markdown reports.</p>
        </div>
      ) : (
        <div className="grid gap-5 lg:grid-cols-12">
          <div className="cg-panel space-y-2 p-4 lg:col-span-4">
            <h3 className="mb-2 text-xs font-semibold uppercase tracking-wider text-slate-400">
              Select Analysis
            </h3>
            <div className="max-h-[480px] space-y-2 overflow-y-auto pr-1">
              {items.map((item) => (
                <button
                  key={item.id}
                  onClick={() => setSelectedId(item.id)}
                  className={`w-full rounded-lg border p-3 text-left text-xs transition ${
                    selectedId === item.id
                      ? 'border-sky-500/50 bg-sky-500/10 text-white'
                      : 'border-slate-800 bg-navy-950/60 text-slate-300 hover:border-slate-700'
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="truncate font-semibold">{item.filename}</span>
                    <SeverityBadge level={item.risk_level} />
                  </div>
                  <p className="mt-1 text-[11px] text-slate-400">
                    {item.language} &bull; Score {item.quality_score}/100 &bull; {item.total_issues} issues
                  </p>
                </button>
              ))}
            </div>
          </div>

          <div className="cg-panel flex flex-col p-5 lg:col-span-8">
            {selected && (
              <>
                <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-800 pb-4">
                  <div>
                    <h3 className="text-base font-semibold text-white">{selected.filename}</h3>
                    <p className="text-xs text-slate-400">
                      {selected.language} &bull; {new Date(selected.created_at).toLocaleString()}
                    </p>
                  </div>
                  <div className="flex flex-wrap gap-2">
                    <button
                      onClick={() => handleExport('pdf')}
                      disabled={exporting !== null}
                      className="cg-btn-primary text-xs"
                    >
                      {exporting === 'pdf' ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Download className="h-3.5 w-3.5" />}
                      Export PDF
                    </button>
                    <button
                      onClick={() => handleExport('markdown')}
                      disabled={exporting !== null}
                      className="cg-btn-secondary text-xs"
                    >
                      <FileText className="h-3.5 w-3.5" />
                      Markdown
                    </button>
                    <button
                      onClick={() => handleExport('json')}
                      disabled={exporting !== null}
                      className="cg-btn-secondary text-xs"
                    >
                      <FileJson className="h-3.5 w-3.5" />
                      JSON
                    </button>
                  </div>
                </div>

                <div className="mt-4 flex-1">
                  <p className="mb-2 text-xs font-medium uppercase tracking-wider text-slate-400">
                    Report Preview (Markdown)
                  </p>
                  <pre className="max-h-[420px] overflow-auto rounded-xl border border-slate-800 bg-slate-950 p-4 font-mono text-xs leading-relaxed text-slate-200 whitespace-pre-wrap">
                    {preview || 'Generating preview...'}
                  </pre>
                </div>
              </>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
