import Editor, { type OnMount } from '@monaco-editor/react';
import { forwardRef, memo, useCallback, useEffect, useImperativeHandle, useRef, useState } from 'react';
import type { CodeIssue } from '../types/api';

export interface StableCodeEditorHandle {
  getValue: () => string;
  setValue: (nextCode: string, preserveUndo?: boolean) => void;
  setLanguage: (monacoLanguage: string) => void;
  revealLine: (line: number, column?: number) => void;
  focus: () => void;
  format: () => void;
  clear: () => void;
  applyIssues: (issues: CodeIssue[]) => void;
  clearIssues: () => void;
}

interface StableCodeEditorProps {
  initialValue?: string;
  placeholder?: string;
  onContentChange?: (content: string) => void;
}

// Module-level constant so Monaco NEVER sees a new options object reference on re-render.
const EDITOR_OPTIONS = {
  fontSize: 13.5,
  lineHeight: 22,
  fontFamily: "'JetBrains Mono', 'Fira Code', 'Cascadia Code', Consolas, monospace",
  minimap: { enabled: false },
  scrollBeyondLastLine: false,
  automaticLayout: true,
  lineNumbers: 'on' as const,
  folding: true,
  wordWrap: 'on' as const,
  padding: { top: 14, bottom: 14 },
  smoothScrolling: true,
  cursorBlinking: 'smooth' as const,
  cursorSmoothCaretAnimation: 'off' as const,
  renderLineHighlight: 'line' as const,
  tabSize: 4,
  fixedOverflowWidgets: true,
  // Keep wheel and touch scrolling inside the editor reliable, including on phones.
  handleMouseWheel: true,
  mouseWheelScrollSensitivity: 1.15,
  fastScrollSensitivity: 5,
  // Keep the editor itself in control of wheel scrolling; show a clear scrollbar
  // so users can scroll long pasted files without hunting for the tiny thumb.
  alwaysConsumeMouseWheel: true,
  scrollbar: { vertical: 'visible', horizontal: 'visible', verticalScrollbarSize: 16, horizontalScrollbarSize: 14, useShadows: true, verticalHasArrows: false, horizontalHasArrows: false },
  scrollBeyondLastColumn: 3,
  accessibilitySupport: 'auto' as const,
};

const StableCodeEditorInner = forwardRef<StableCodeEditorHandle, StableCodeEditorProps>(
  function StableCodeEditorInner(
    { initialValue = '', placeholder = 'Paste your code here or upload a file...', onContentChange },
    ref
  ) {
    const editorRef = useRef<Parameters<OnMount>[0] | null>(null);
    const monacoRef = useRef<Parameters<OnMount>[1] | null>(null);
    const decorationsRef = useRef<string[]>([]);
    const changeDisposableRef = useRef<{ dispose: () => void } | null>(null);
    const contentRef = useRef<string>(initialValue);
    const callbackRef = useRef(onContentChange);
    const [isEmpty, setIsEmpty] = useState(initialValue.length === 0);

    // Keep callback ref fresh without re-subscribing Monaco listeners
    useEffect(() => {
      callbackRef.current = onContentChange;
    }, [onContentChange]);

    const applyIssuesImpl = useCallback((issues: CodeIssue[]) => {
      const editor = editorRef.current;
      const monaco = monacoRef.current;
      if (!editor) return;
      const model = editor.getModel();
      if (!model) return;

      const lineCount = model.getLineCount();
      const valid = issues.filter(
        (i) => typeof i.line_number === 'number' && i.line_number >= 1 && i.line_number <= lineCount
      );

      decorationsRef.current = editor.deltaDecorations(
        decorationsRef.current,
        valid.map((i) => ({
          range: {
            startLineNumber: i.line_number!,
            startColumn: 1,
            endLineNumber: i.end_line_number || i.line_number!,
            endColumn: 1,
          },
          options: {
            isWholeLine: true,
            className:
              i.severity === 'Critical'
                ? 'cg-line-critical'
                : i.severity === 'High'
                  ? 'cg-line-high'
                  : i.severity === 'Medium'
                    ? 'cg-line-medium'
                    : 'cg-line-low',
            hoverMessage: { value: `**[${i.severity}] ${i.title}**\n\n${i.description}` },
          },
        }))
      );

      if (monaco) {
        monaco.editor.setModelMarkers(
          model,
          'codeguardian',
          valid.map((i) => ({
            startLineNumber: i.line_number!,
            startColumn: 1,
            endLineNumber: i.end_line_number || i.line_number!,
            endColumn: model.getLineMaxColumn(i.line_number!),
            message: `[${i.category}] ${i.title}: ${i.description}`,
            severity:
              i.severity === 'Critical' || i.severity === 'High'
                ? monaco.MarkerSeverity.Error
                : i.severity === 'Medium'
                  ? monaco.MarkerSeverity.Warning
                  : monaco.MarkerSeverity.Info,
          }))
        );
      }
    }, []);

    const clearIssuesImpl = useCallback(() => {
      const editor = editorRef.current;
      const monaco = monacoRef.current;
      if (!editor) return;
      decorationsRef.current = editor.deltaDecorations(decorationsRef.current, []);
      const model = editor.getModel();
      if (monaco && model) {
        monaco.editor.setModelMarkers(model, 'codeguardian', []);
      }
    }, []);

    const handleMount: OnMount = useCallback((editor, monaco) => {
      editorRef.current = editor;
      monacoRef.current = monaco;

      // Ensure no duplicate listener ever attaches
      changeDisposableRef.current?.dispose();
      changeDisposableRef.current = editor.onDidChangeModelContent(() => {
        const current = editor.getValue();
        contentRef.current = current;
        const emptyNow = current.length === 0;
        // Toggle React state ONLY on empty <-> non-empty transitions (not per keystroke!)
        setIsEmpty((prev) => (prev === emptyNow ? prev : emptyNow));
        callbackRef.current?.(current);
      });

      const current = editor.getValue();
      contentRef.current = current;
      setIsEmpty(current.length === 0);
    }, []);

    useEffect(() => {
      return () => {
        changeDisposableRef.current?.dispose();
        changeDisposableRef.current = null;
      };
    }, []);

    useImperativeHandle(
      ref,
      () => ({
        getValue: () => editorRef.current?.getValue() ?? contentRef.current,
        setValue: (nextCode: string, preserveUndo = true) => {
          contentRef.current = nextCode;
          const editor = editorRef.current;
          const model = editor?.getModel();
          if (!editor || !model) {
            setIsEmpty(nextCode.length === 0);
            return;
          }
          if (editor.getValue() === nextCode) return;
          if (preserveUndo) {
            editor.pushUndoStop();
            editor.executeEdits('codeguardian', [
              {
                range: model.getFullModelRange(),
                text: nextCode,
                forceMoveMarkers: true,
              },
            ]);
            editor.pushUndoStop();
          } else {
            model.setValue(nextCode);
          }
          setIsEmpty(nextCode.length === 0);
        },
        setLanguage: (monacoLanguage: string) => {
          const monaco = monacoRef.current;
          const model = editorRef.current?.getModel();
          if (!monaco || !model) return;
          if (model.getLanguageId() !== monacoLanguage) {
            monaco.editor.setModelLanguage(model, monacoLanguage);
          }
        },
        revealLine: (line: number, column = 1) => {
          const editor = editorRef.current;
          if (!editor) return;
          editor.revealLineInCenter(line);
          editor.setPosition({ lineNumber: line, column: Math.max(1, column) });
          editor.focus();
        },
        focus: () => editorRef.current?.focus(),
        format: () => {
          editorRef.current?.getAction('editor.action.formatDocument')?.run();
        },
        clear: () => {
          contentRef.current = '';
          const editor = editorRef.current;
          const model = editor?.getModel();
          if (editor && model) {
            editor.pushUndoStop();
            editor.executeEdits('codeguardian', [
              { range: model.getFullModelRange(), text: '' },
            ]);
            editor.pushUndoStop();
          }
          clearIssuesImpl();
          setIsEmpty(true);
          editor?.focus();
        },
        applyIssues: applyIssuesImpl,
        clearIssues: clearIssuesImpl,
      }),
      [applyIssuesImpl, clearIssuesImpl]
    );

    return (
      <div className="cg-code-editor relative h-full w-full min-h-0 min-w-0 overflow-hidden rounded-xl bg-[#1e1e1e]">
        {isEmpty && (
          <div className="pointer-events-none absolute left-[64px] top-[14px] z-10 select-none font-mono text-[13.5px] leading-[22px] text-slate-500">
            {placeholder}
          </div>
        )}
        <Editor
          height="100%"
          theme="vs-dark"
          defaultLanguage="plaintext"
          defaultValue={initialValue}
          onMount={handleMount}
          options={EDITOR_OPTIONS}
          loading={
            <div className="flex h-full w-full items-center justify-center bg-[#1e1e1e] text-xs text-slate-400">
              Loading editor...
            </div>
          }
        />
      </div>
    );
  }
);

export const StableCodeEditor = memo(StableCodeEditorInner);
