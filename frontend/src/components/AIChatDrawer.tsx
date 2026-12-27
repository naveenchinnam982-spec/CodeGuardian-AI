import { AlertCircle, Bot, Loader2, Send, X } from 'lucide-react';
import { useState } from 'react';
import { api } from '../services/api';
import type { AnalysisResult, ChatMessage } from '../types/api';

interface AIChatDrawerProps {
  open: boolean;
  onClose: () => void;
  code: string;
  language: string;
  result: AnalysisResult | null;
  aiConfigured: boolean;
}

const SUGGESTED_PROMPTS = [
  'Explain this code line by line.',
  'What is the time and space complexity?',
  'Which detected issue should I fix first?',
  'How can I make this function safer?',
];

export function AIChatDrawer({ open, onClose, code, language, result, aiConfigured }: AIChatDrawerProps) {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (!open) return null;

  const sendMessage = async (text: string) => {
    const trimmed = text.trim();
    if (!trimmed || loading) return;

    const userMsg: ChatMessage = { role: 'user', content: trimmed };
    setMessages((prev) => [...prev, userMsg]);
    setInput('');
    setError(null);
    setLoading(true);

    try {
      const findings = result
        ? [
            ...(result.syntax_errors || []),
            ...result.bugs,
            ...result.security_issues,
            ...result.performance_issues,
            ...result.quality_issues,
          ].map((i) => ({
            id: i.id,
            title: i.title,
            category: i.category,
            severity: i.severity,
            line_number: i.line_number,
            verification: i.verification,
          }))
        : [];

      const res = await api.chat({
        message: trimmed,
        code,
        language,
        analysis_summary: result?.summary,
        findings,
        history: messages.slice(-8),
      });

      setMessages((prev) => [...prev, { role: 'assistant', content: res.reply }]);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to reach AI assistant.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="fixed inset-y-0 right-0 z-50 flex w-full max-w-md flex-col border-l border-slate-800 bg-navy-900 shadow-2xl">
      <div className="flex items-center justify-between border-b border-slate-800 px-4 py-3.5">
        <div className="flex items-center gap-2.5">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-sky-500/15 text-sky-400">
            <Bot className="h-4 w-4" />
          </div>
          <div>
            <h3 className="text-sm font-semibold text-white">Contextual AI Assistant</h3>
            <p className="text-[11px] text-slate-400">
              {aiConfigured ? `Grounded in ${language} editor & findings` : 'AI Not Configured'}
            </p>
          </div>
        </div>
        <button
          onClick={onClose}
          className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-800 hover:text-white"
          aria-label="Close AI assistant"
        >
          <X className="h-4 w-4" />
        </button>
      </div>

      <div className="flex-1 space-y-3 overflow-y-auto p-4">
        {!aiConfigured && (
          <div className="rounded-lg border border-amber-500/30 bg-amber-500/10 p-3 text-xs text-amber-200">
            <p className="font-medium">AI Not Configured</p>
            <p className="mt-1 text-amber-100/80">
              Set <code className="rounded bg-black/30 px-1">GEMINI_API_KEY</code> in{' '}
              <code className="rounded bg-black/30 px-1">backend/.env</code> and restart the backend to enable chat.
            </p>
          </div>
        )}

        {messages.length === 0 && (
          <div className="space-y-3 pt-4">
            <p className="text-xs text-slate-400">Ask a question about the current code or analysis results:</p>
            <div className="grid gap-2">
              {SUGGESTED_PROMPTS.map((prompt) => (
                <button
                  key={prompt}
                  onClick={() => sendMessage(prompt)}
                  disabled={!aiConfigured || loading}
                  className="rounded-lg border border-slate-800 bg-navy-850 px-3 py-2 text-left text-xs text-slate-200 transition hover:border-sky-500/50 hover:bg-navy-800 disabled:opacity-50"
                >
                  {prompt}
                </button>
              ))}
            </div>
          </div>
        )}

        {messages.map((msg, idx) => (
          <div
            key={idx}
            className={`rounded-xl px-3.5 py-2.5 text-sm leading-relaxed whitespace-pre-wrap ${
              msg.role === 'user'
                ? 'ml-8 bg-sky-500/20 text-sky-100 border border-sky-500/30'
                : 'mr-4 bg-navy-850 text-slate-200 border border-slate-800'
            }`}
          >
            {msg.content}
          </div>
        ))}

        {loading && (
          <div className="flex items-center gap-2 text-xs text-slate-400">
            <Loader2 className="h-4 w-4 animate-spin text-sky-400" />
            Thinking with analysis context...
          </div>
        )}

        {error && (
          <div className="flex items-start gap-2 rounded-lg border border-red-500/30 bg-red-500/10 p-3 text-xs text-red-300">
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
            <span>{error}</span>
          </div>
        )}
      </div>

      <form
        onSubmit={(e) => {
          e.preventDefault();
          sendMessage(input);
        }}
        className="border-t border-slate-800 p-3"
      >
        <div className="flex gap-2">
          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder={aiConfigured ? 'Ask about bugs, fixes, complexity...' : 'Configure Gemini API key first'}
            disabled={!aiConfigured || loading}
            className="cg-input flex-1"
          />
          <button
            type="submit"
            disabled={!aiConfigured || loading || !input.trim()}
            className="cg-btn-primary px-3"
            aria-label="Send message"
          >
            <Send className="h-4 w-4" />
          </button>
        </div>
      </form>
    </div>
  );
}
