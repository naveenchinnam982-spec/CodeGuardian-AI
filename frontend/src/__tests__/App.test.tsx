import { act, render, screen, waitFor } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { App } from '../App';
import { ResultsPanel } from '../components/ResultsPanel';
import { api } from '../services/api';
import { detectLanguageLocally } from '../utils/localDetect';
import type { AnalysisResult } from '../types/api';

describe('CodeGuardian AI Simplified Frontend', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    globalThis.fetch = vi.fn((input: RequestInfo | URL) => {
      const url = String(input);
      if (url.includes('/api/health')) {
        return Promise.resolve(
          new Response(
            JSON.stringify({
              status: 'ok',
              service: 'CodeGuardian AI',
              version: '1.0.0',
              database_type: 'sqlite',
              supported_languages: ['Python', 'JavaScript'],
            }),
            { status: 200, headers: { 'Content-Type': 'application/json' } }
          )
        );
      }
      if (url.includes('/api/ai/status')) {
        return Promise.resolve(
          new Response(
            JSON.stringify({
              provider: 'Google Gemini',
              configured: false,
              model: null,
              status: 'not_configured',
              message: 'AI Not Configured',
              static_analyzers_available: { python_ast: true, ruff: true, bandit: true },
            }),
            { status: 200, headers: { 'Content-Type': 'application/json' } }
          )
        );
      }
      return Promise.resolve(new Response(JSON.stringify({}), { status: 200 }));
    }) as unknown as typeof fetch;
  });

  it('renders clean 4-item sidebar, header, and honest AI status', async () => {
    render(<App />);
    await waitFor(() => {
      expect(screen.getByText('AI Not Configured')).toBeInTheDocument();
    });
    expect(screen.getByText('Intelligent Code Analysis')).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Analyzer' })).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Repository Scanner' })).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Analysis History' })).toBeInTheDocument();
    expect(screen.getAllByRole('link', { name: 'Settings' }).length).toBeGreaterThanOrEqual(1);
    expect(screen.getByRole('button', { name: /Analyze Code/i })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Analyze & Fix/i })).toBeInTheDocument();
  });

  it('detects languages locally without API calls during typing', () => {
    const py = detectLanguageLocally('def calculate(a, b):\n    result = a + b\n    return result\n\nprint(calculate(10, 20))\n');
    expect(py?.recognized).toBe(true);
    expect(py?.language).toBe('Python');
    expect(py?.monacoLanguage).toBe('python');

    const js = detectLanguageLocally('const sum = (a, b) => {\n  console.log(a + b);\n};\n');
    expect(js?.language).toBe('JavaScript');
    expect(js?.monacoLanguage).toBe('javascript');
  });

  it('renders simplified 4-tab ResultsPanel and triggers jump-to-line', async () => {
    const sample: AnalysisResult = {
      summary: 'Detected critical eval usage.',
      language: 'Python',
      quality_score: 65,
      risk_level: 'Critical',
      total_issues: 1,
      syntax_errors: [],
      bugs: [],
      security_issues: [
        {
          id: 'AST-001',
          title: "Use of dangerous built-in 'eval()'",
          category: 'Security',
          severity: 'Critical',
          line_number: 4,
          tool: 'Python AST',
          description: 'Executes arbitrary code.',
          impact: 'RCE risk',
          recommendation: 'Use ast.literal_eval',
          confidence: 'High',
          verification: 'Confirmed static analysis',
        },
      ],
      performance_issues: [],
      quality_issues: [],
      suggestions: [],
      corrected_code: null,
      change_summary: [],
      static_analyzers: [
        { name: 'Python AST', executed: true, status: 'executed', message: 'Completed', findings_count: 1 },
      ],
      ai_status: 'not_configured',
      ai_error: 'AI Not Configured',
      disclaimer: 'AI findings require review.',
    };

    const jumpSpy = vi.fn();
    render(<ResultsPanel result={sample} onJumpToLine={jumpSpy} onOpenDiff={() => {}} />);

    expect(screen.getByRole('button', { name: 'Overview' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Errors/i })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Security/i })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Corrected Code' })).toBeInTheDocument();
    expect(screen.getByText('65/100')).toBeInTheDocument();

    await act(async () => {
      screen.getByRole('button', { name: /Security/i }).click();
    });
    const issueTitle = await screen.findByText("Use of dangerous built-in 'eval()'");
    issueTitle.click();
    expect(jumpSpy).toHaveBeenCalledWith(4);
  });

  it('gives clear diagnostics for HTML responses, 404, 429, and 503 instead of generic errors', async () => {
    globalThis.fetch = vi.fn(() =>
      Promise.resolve(new Response('<!doctype html><html></html>', { status: 200, headers: { 'Content-Type': 'text/html' } }))
    ) as unknown as typeof fetch;
    await expect(api.health()).rejects.toThrow(/non-JSON response/i);

    globalThis.fetch = vi.fn(() =>
      Promise.resolve(new Response(JSON.stringify({ detail: 'Not Found' }), { status: 404, headers: { 'Content-Type': 'application/json' } }))
    ) as unknown as typeof fetch;
    await expect(api.analyze({ code: 'print(1)', mode: 'complete' })).rejects.toThrow(/VITE_API_BASE_URL/i);

    globalThis.fetch = vi.fn(() =>
      Promise.resolve(new Response(JSON.stringify({}), { status: 429, headers: { 'Content-Type': 'application/json' } }))
    ) as unknown as typeof fetch;
    await expect(api.analyze({ code: 'print(1)', mode: 'complete' })).rejects.toThrow(/quota/i);

    globalThis.fetch = vi.fn(() =>
      Promise.resolve(new Response(JSON.stringify({ detail: 'AI Not Configured' }), { status: 503, headers: { 'Content-Type': 'application/json' } }))
    ) as unknown as typeof fetch;
    await expect(api.testAI()).rejects.toThrow(/AI Not Configured/i);
  });
});
