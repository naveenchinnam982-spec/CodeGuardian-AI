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

  it('renders clean top-header navigation and Website Scanner home page', async () => {
    render(<App />);
    await waitFor(() => {
      expect(screen.getByText('AI Not Configured')).toBeInTheDocument();
    });
    expect(screen.getByRole('link', { name: 'Website Scanner' })).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Code Analyzer' })).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Scan History' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /SCAN WEBSITE/i })).toBeInTheDocument();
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

  it('renders simplified ResultsPanel with All Issues, Errors, Warnings, Fixed Code, line/col jump, and Apply/Restore', async () => {
    const sample: AnalysisResult = {
      summary: 'Two undefined names detected.',
      language: 'Python',
      quality_score: 56,
      risk_level: 'Critical',
      total_issues: 1,
      syntax_errors: [],
      bugs: [
        {
          id: 'RUFF-001',
          title: '[F821] Undefined name `nu`',
          category: 'Bug',
          severity: 'Critical',
          line_number: 2,
          column_number: 7,
          code_snippet: 'print(nu)',
          file_path: 'demo.py',
          tool: 'Ruff',
          description: 'Undefined name `nu`.',
          impact: 'Raises NameError at runtime.',
          recommendation: 'Replace nu with num.',
          confidence: 'High',
          verification: 'Confirmed static analysis',
        },
      ],
      security_issues: [],
      performance_issues: [],
      quality_issues: [],
      suggestions: [],
      corrected_code: 'num = 5\nprint(num)\n',
      change_summary: ['Replaced undefined nu with num.'],
      validation: {
        original_language: 'Python',
        fixed_language: 'Python',
        issues_before: 1,
        issues_after: 0,
        fixed_issues: [],
        remaining_issues: [],
        new_issues: [],
        static_analyzers: [],
        status: 'improved',
        validation_label: 'Fixed and validated',
        summary: 'Resolved all detected issues.',
        ai_status: 'skipped',
        disclaimer: 'Static checks only.',
      },
      static_analyzers: [],
      ai_status: 'completed',
      ai_model: 'gemini-test',
      disclaimer: 'AI findings require review.',
    };

    const jumpSpy = vi.fn();
    const applySpy = vi.fn();
    const restoreSpy = vi.fn();
    const fixIssueSpy = vi.fn();

    render(
      <ResultsPanel
        result={sample}
        hasOriginalSnapshot={true}
        onJumpToLine={jumpSpy}
        onOpenDiff={() => {}}
        onApplyFix={applySpy}
        onRestoreOriginal={restoreSpy}
        onFixIssue={fixIssueSpy}
        onDownloadCorrected={() => {}}
      />
    );

    expect(screen.getByRole('button', { name: /All Issues/i })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Errors/i })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Warnings/i })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Fixed Code' })).toBeInTheDocument();
    expect(screen.getByText('Fixed and validated')).toBeInTheDocument();

    screen.getByRole('button', { name: /Apply All Fixes/i }).click();
    expect(applySpy).toHaveBeenCalledWith('num = 5\nprint(num)\n');

    screen.getByRole('button', { name: /Restore Original Code/i }).click();
    expect(restoreSpy).toHaveBeenCalledTimes(1);

    await waitFor(() => {
      screen.getByRole('button', { name: /All Issues/i }).click();
    });
    const title = await screen.findByText('[F821] Undefined name `nu`');
    expect(screen.getByText('Line 2, Col 7')).toBeInTheDocument();
    expect(screen.getByText('print(nu)')).toBeInTheDocument();
    title.click();
    expect(jumpSpy).toHaveBeenCalledWith(2, 7);

    screen.getByRole('button', { name: /Fix This Error/i }).click();
    expect(fixIssueSpy).toHaveBeenCalledTimes(1);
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
