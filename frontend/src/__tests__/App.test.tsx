import { render, screen, waitFor } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { App } from '../App';
import { ResultsPanel } from '../components/ResultsPanel';
import { api } from '../services/api';
import { detectLanguageLocally } from '../utils/localDetect';
import type { AnalysisResult } from '../types/api';

describe('CodeGuardian AI Simplified Analyzer & Auto Fix', () => {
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
              supported_languages: ['Python', 'JavaScript', 'Java'],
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

  it('renders clean sidebar, header, and prominent Analyze & Fix button', async () => {
    render(<App />);
    await waitFor(() => {
      expect(screen.getByText('AI Not Configured')).toBeInTheDocument();
    });
    expect(screen.getByText('Intelligent Code Analysis')).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Analyzer' })).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Repository Scanner' })).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Analysis History' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Analyze Code/i })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Analyze & Fix/i })).toBeInTheDocument();
  });

  it('detects short Python snippets, JavaScript, and Java locally without API calls', () => {
    const shortPy = detectLanguageLocally('num=5\nprint("nu")\n');
    expect(shortPy?.recognized).toBe(true);
    expect(shortPy?.language).toBe('Python');
    expect(shortPy?.monacoLanguage).toBe('python');

    const js = detectLanguageLocally('const x = 10;\nconsole.log(y);\n');
    expect(js?.language).toBe('JavaScript');
    expect(js?.monacoLanguage).toBe('javascript');

    const java = detectLanguageLocally(
      'public class Main {\n  public static void main(String[] args) {\n    System.out.println("Hello")\n  }\n}\n'
    );
    expect(java?.language).toBe('Java');
    expect(java?.monacoLanguage).toBe('java');
  });

  it('renders simplified ResultsPanel with Analysis Results, Corrected Code, Apply Fix, Restore Original, and jump-to-line', async () => {
    const sample: AnalysisResult = {
      summary: 'Misspelled string literal instead of variable.',
      language: 'Python',
      quality_score: 80,
      risk_level: 'Low',
      total_issues: 1,
      syntax_errors: [],
      bugs: [
        {
          id: 'ERR-001',
          title: 'Prints literal "nu" instead of variable num',
          category: 'Bug',
          severity: 'Medium',
          line_number: 2,
          tool: 'Gemini AI',
          description: 'Likely intended to print the assigned variable num.',
          impact: 'Prints wrong output.',
          recommendation: 'Replace print("nu") with print(num).',
          confidence: 'High',
          verification: 'AI identified',
        },
      ],
      security_issues: [],
      performance_issues: [],
      quality_issues: [],
      suggestions: [],
      corrected_code: 'num = 5\nprint(num)\n',
      change_summary: ['Printed variable num instead of literal "nu".'],
      static_analyzers: [],
      ai_status: 'completed',
      ai_model: 'gemini-2.5-flash',
      disclaimer: 'AI findings require review.',
    };

    const jumpSpy = vi.fn();
    const applySpy = vi.fn();
    const restoreSpy = vi.fn();

    render(
      <ResultsPanel
        result={sample}
        hasOriginalSnapshot={true}
        onJumpToLine={jumpSpy}
        onOpenDiff={() => {}}
        onApplyFix={applySpy}
        onRestoreOriginal={restoreSpy}
        onDownloadCorrected={() => {}}
      />
    );

    expect(screen.getByText('Python')).toBeInTheDocument();
    expect(screen.getByText('1 issue found')).toBeInTheDocument();
    expect(screen.getByText('Fix ready')).toBeInTheDocument();
    expect(screen.getByText('Analysis Results')).toBeInTheDocument();
    expect(screen.getByText('Corrected Code')).toBeInTheDocument();

    screen.getByText('Prints literal "nu" instead of variable num').click();
    expect(jumpSpy).toHaveBeenCalledWith(2);

    screen.getByRole('button', { name: /Apply Fix/i }).click();
    expect(applySpy).toHaveBeenCalledWith('num = 5\nprint(num)\n');

    screen.getByRole('button', { name: /Restore Original/i }).click();
    expect(restoreSpy).toHaveBeenCalledTimes(1);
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
