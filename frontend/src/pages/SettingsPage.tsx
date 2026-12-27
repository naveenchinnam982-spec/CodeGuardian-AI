import { CheckCircle2, RefreshCw, Shield, XCircle } from 'lucide-react';
import { useEffect, useState } from 'react';
import { useAppStatus } from '../hooks/useAppStatus';
import { API_BASE_URL, api } from '../services/api';
import type { LimitsResponse } from '../types/api';

export function SettingsPage() {
  const { aiStatus, health, backendReachable, storeSourceDefault, setStoreSourceDefault, refreshStatus } =
    useAppStatus();
  const [limits, setLimits] = useState<LimitsResponse | null>(null);
  const [refreshing, setRefreshing] = useState(false);
  const [testingAI, setTestingAI] = useState(false);
  const [testResult, setTestResult] = useState<{ ok: boolean; message: string } | null>(null);

  useEffect(() => {
    api.limits().then(setLimits).catch(() => {});
  }, []);

  const handleRefresh = async () => {
    setRefreshing(true);
    await refreshStatus();
    const lim = await api.limits().catch(() => null);
    if (lim) setLimits(lim);
    setRefreshing(false);
  };

  const handleTestAI = async () => {
    setTestingAI(true);
    setTestResult(null);
    try {
      const res = await api.testAI();
      setTestResult({
        ok: res.connected,
        message: res.connected
          ? `Live connection verified with ${res.provider} (${res.model}) in ${res.latency_ms} ms.`
          : 'Gemini responded with an empty message.',
      });
    } catch (err) {
      setTestResult({
        ok: false,
        message: err instanceof Error ? err.message : 'Unable to reach Gemini API.',
      });
    } finally {
      setTestingAI(false);
    }
  };

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <div className="cg-panel flex flex-wrap items-center justify-between gap-4 p-6">
        <div>
          <h2 className="text-lg font-semibold text-white">System & AI Configuration</h2>
          <p className="mt-1 text-xs text-slate-400">
            API keys are stored exclusively on the backend in environment variables and never exposed to the browser.
          </p>
        </div>
        <button onClick={handleRefresh} disabled={refreshing} className="cg-btn-secondary text-xs">
          <RefreshCw className={`h-3.5 w-3.5 ${refreshing ? 'animate-spin' : ''}`} />
          Refresh Status
        </button>
      </div>

      {/* AI Connection Status */}
      <div className="cg-panel p-6">
        <h3 className="text-sm font-semibold text-white">Google Gemini AI Integration</h3>
        <div className="mt-3 flex flex-wrap items-center gap-3 rounded-lg border border-slate-800 bg-navy-950/70 p-4">
          {backendReachable && aiStatus?.configured ? (
            <CheckCircle2 className="h-5 w-5 text-emerald-400" />
          ) : (
            <XCircle className="h-5 w-5 text-amber-400" />
          )}
          <div>
            <p className="text-sm font-medium text-white">
              {!backendReachable
                ? 'Backend Unreachable'
                : aiStatus?.configured
                  ? `AI Configured — ${aiStatus.provider} (${aiStatus.model})`
                  : 'AI Not Configured'}
            </p>
            <p className="mt-0.5 text-xs text-slate-400">
              {aiStatus?.message ||
                (API_BASE_URL
                  ? `Unable to reach backend API at ${API_BASE_URL}. Verify the service is running and CORS allows ${window.location.origin}.`
                  : import.meta.env.PROD
                    ? 'VITE_API_BASE_URL is not configured. Set it in Netlify environment variables to your Render FastAPI URL and redeploy.'
                    : 'Unable to reach the FastAPI backend via /api proxy. Start the backend server.')}
            </p>
          </div>
          {backendReachable && aiStatus?.configured && (
            <button
              type="button"
              onClick={handleTestAI}
              disabled={testingAI}
              className="cg-btn-secondary ml-auto text-xs"
            >
              {testingAI ? 'Testing...' : 'Test Live Connection'}
            </button>
          )}
        </div>

        {testResult && (
          <div
            className={`mt-3 rounded-lg border p-3 text-xs ${
              testResult.ok
                ? 'border-emerald-500/30 bg-emerald-500/10 text-emerald-200'
                : 'border-red-500/30 bg-red-500/10 text-red-200'
            }`}
          >
            {testResult.message}
          </div>
        )}

        <div className="mt-4 rounded-lg border border-slate-800 bg-slate-950 p-4 text-xs text-slate-300">
          <p className="mb-2 font-semibold text-sky-400">How to enable Gemini AI analysis</p>
          <ol className="list-inside list-decimal space-y-1 text-slate-300">
            <li>Copy <code className="text-cyan-300">backend/.env.example</code> to <code className="text-cyan-300">backend/.env</code>.</li>
            <li>Set <code className="text-cyan-300">GEMINI_API_KEY</code> to your Google AI Studio key.</li>
            <li>Optionally set <code className="text-cyan-300">GEMINI_MODEL</code> (leave blank to auto-select a supported model from your key).</li>
            <li>Restart the FastAPI backend server and click <strong>Refresh Status</strong>.</li>
          </ol>
        </div>
      </div>

      {/* Static Analyzers */}
      <div className="cg-panel p-6">
        <h3 className="text-sm font-semibold text-white">Local Static Analyzers</h3>
        <p className="mt-1 text-xs text-slate-400">
          Tools detected on the backend server host. Unavailable tools are clearly reported per scan.
        </p>
        <div className="mt-4 grid gap-3 sm:grid-cols-2 md:grid-cols-3">
          {aiStatus &&
            Object.entries(aiStatus.static_analyzers_available).map(([name, ok]) => (
              <div
                key={name}
                className="flex items-center justify-between rounded-lg border border-slate-800 bg-navy-950/60 px-3.5 py-2.5 text-xs"
              >
                <span className="font-mono text-slate-200">{name}</span>
                <span
                  className={`rounded px-2 py-0.5 text-[11px] font-medium ${
                    ok ? 'bg-emerald-500/15 text-emerald-300' : 'bg-slate-700/50 text-slate-400'
                  }`}
                >
                  {ok ? 'Available' : 'Unavailable'}
                </span>
              </div>
            ))}
        </div>
      </div>

      {/* Privacy & Storage */}
      <div className="cg-panel p-6">
        <div className="flex items-start gap-3">
          <Shield className="mt-0.5 h-5 w-5 text-sky-400" />
          <div className="flex-1">
            <h3 className="text-sm font-semibold text-white">Privacy & Source Storage</h3>
            <p className="mt-1 text-xs text-slate-400">
              By default, submitted source code is analyzed in memory and <strong>not saved</strong> to the database
              (only a SHA-256 hash and findings metadata are persisted). You can opt in per scan or change your default below.
            </p>
            <label className="mt-3 inline-flex cursor-pointer items-center gap-2 text-xs text-slate-200">
              <input
                type="checkbox"
                checked={storeSourceDefault}
                onChange={(e) => setStoreSourceDefault(e.target.checked)}
                className="rounded border-slate-600 bg-navy-950 text-sky-500"
              />
              Enable &ldquo;Save source code in DB&rdquo; by default on the Analyze Code page
            </label>
          </div>
        </div>
      </div>

      {/* Backend Info & Limits */}
      <div className="cg-panel p-6">
        <h3 className="text-sm font-semibold text-white">Backend Runtime & Security Limits</h3>
        <div className="mt-3 grid gap-3 text-xs sm:grid-cols-2 lg:grid-cols-3">
          <div className="rounded-lg border border-slate-800 bg-navy-950/60 p-3">
            <p className="text-slate-400">Database Engine</p>
            <p className="mt-1 font-mono text-white uppercase">{health?.database_type || '—'}</p>
          </div>
          <div className="rounded-lg border border-slate-800 bg-navy-950/60 p-3">
            <p className="text-slate-400">Max Code Size</p>
            <p className="mt-1 font-mono text-white">
              {limits ? `${(limits.max_code_size / 1000).toFixed(0)} KB` : '—'}
            </p>
          </div>
          <div className="rounded-lg border border-slate-800 bg-navy-950/60 p-3">
            <p className="text-slate-400">Max ZIP Upload</p>
            <p className="mt-1 font-mono text-white">
              {limits ? `${limits.max_upload_size_mb} MB / ${limits.max_zip_files} files` : '—'}
            </p>
          </div>
          <div className="rounded-lg border border-slate-800 bg-navy-950/60 p-3">
            <p className="text-slate-400">Max Extracted ZIP</p>
            <p className="mt-1 font-mono text-white">{limits ? `${limits.max_zip_extracted_mb} MB` : '—'}</p>
          </div>
          <div className="rounded-lg border border-slate-800 bg-navy-950/60 p-3">
            <p className="text-slate-400">Rate Limit</p>
            <p className="mt-1 font-mono text-white">{limits ? `${limits.rate_limit_per_minute} req/min` : '—'}</p>
          </div>
          <div className="rounded-lg border border-slate-800 bg-navy-950/60 p-3">
            <p className="text-slate-400">API Version</p>
            <p className="mt-1 font-mono text-white">{health?.version || '—'}</p>
          </div>
        </div>
      </div>
    </div>
  );
}
