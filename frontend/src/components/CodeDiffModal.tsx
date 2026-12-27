import { DiffEditor } from '@monaco-editor/react';
import { Check, Copy, Download, X } from 'lucide-react';
import { useState } from 'react';
import { MONACO_LANGUAGE_MAP } from '../types/api';

interface CodeDiffModalProps {
  open: boolean;
  onClose: () => void;
  originalCode: string;
  correctedCode: string;
  language: string;
  filename: string;
  changeSummary: string[];
  onApply: (code: string) => void;
}

export function CodeDiffModal({
  open,
  onClose,
  originalCode,
  correctedCode,
  language,
  filename,
  changeSummary,
  onApply,
}: CodeDiffModalProps) {
  const [copied, setCopied] = useState(false);

  if (!open) return null;

  const monacoLang = MONACO_LANGUAGE_MAP[language] || 'plaintext';

  const handleCopy = async () => {
    await navigator.clipboard.writeText(correctedCode);
    setCopied(true);
    setTimeout(() => setCopied(false), 1800);
  };

  const handleDownload = () => {
    const blob = new Blob([correctedCode], { type: 'text/plain;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = filename.includes('.') ? filename.replace(/(\.[^.]+)$/, '.fixed$1') : `${filename}.fixed`;
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/80 p-3 backdrop-blur-sm sm:p-6">
      <div className="cg-panel flex h-[90vh] w-full max-w-6xl flex-col overflow-hidden border-slate-700 bg-navy-900 shadow-2xl">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-800 px-5 py-3.5">
          <div>
            <h2 className="text-base font-semibold text-white">Review Proposed Changes (Diff Preview)</h2>
            <p className="text-xs text-slate-400">
              Original code is never overwritten automatically. Verify changes before applying.
            </p>
          </div>
          <button
            onClick={onClose}
            className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-800 hover:text-white"
            aria-label="Close diff preview"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        {changeSummary.length > 0 && (
          <div className="border-b border-slate-800 bg-navy-950/60 px-5 py-2.5">
            <p className="mb-1 text-xs font-medium uppercase tracking-wider text-sky-400">Changes Summary</p>
            <ul className="list-inside list-disc space-y-0.5 text-xs text-slate-300">
              {changeSummary.map((item, idx) => (
                <li key={idx}>{item}</li>
              ))}
            </ul>
          </div>
        )}

        <div className="min-h-0 flex-1 bg-[#1e1e1e]">
          <DiffEditor
            height="100%"
            theme="vs-dark"
            language={monacoLang}
            original={originalCode}
            modified={correctedCode}
            options={{
              readOnly: true,
              renderSideBySide: true,
              minimap: { enabled: false },
              fontSize: 13,
              scrollBeyondLastLine: false,
            }}
          />
        </div>

        <div className="flex flex-wrap items-center justify-between gap-2 border-t border-slate-800 bg-navy-900 px-5 py-3">
          <div className="flex flex-wrap gap-2">
            <button onClick={handleCopy} className="cg-btn-secondary">
              {copied ? <Check className="h-4 w-4 text-emerald-400" /> : <Copy className="h-4 w-4" />}
              {copied ? 'Copied' : 'Copy Corrected'}
            </button>
            <button onClick={handleDownload} className="cg-btn-secondary">
              <Download className="h-4 w-4" />
              Download Fixed
            </button>
          </div>
          <div className="flex gap-2">
            <button onClick={onClose} className="cg-btn-secondary">
              Reject
            </button>
            <button
              onClick={() => {
                onApply(correctedCode);
                onClose();
              }}
              className="cg-btn-primary"
            >
              <Check className="h-4 w-4" />
              Apply Suggested Fix
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
