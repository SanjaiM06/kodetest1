import { useEffect, useRef } from "react";
import Editor from "@monaco-editor/react";

export default function MonacoCodeEditor({
  language = "python",
  code,
  onChange,
  onRunShortcut,
  onResetStarter,
  canReset = false,
  errorLine = null,
}) {
  const editorRef = useRef(null);
  const monacoRef = useRef(null);
  const decorationsRef = useRef([]);

  const isSql = language === "sql";

  const handleMount = (editor, monaco) => {
    editorRef.current = editor;
    monacoRef.current = monaco;

    editor.addCommand(monaco.KeyMod.CtrlCmd | monaco.KeyCode.Enter, () => {
      if (onRunShortcut) onRunShortcut();
    });
  };

  useEffect(() => {
    const editor = editorRef.current;
    const monaco = monacoRef.current;
    if (!editor || !monaco) return;

    if (errorLine && errorLine > 0) {
      decorationsRef.current = editor.deltaDecorations(decorationsRef.current, [
        {
          range: new monaco.Range(errorLine, 1, errorLine, 1),
          options: {
            isWholeLine: true,
            className: "lc-error-line-highlight",
            glyphMarginClassName: "lc-error-line-glyph",
          },
        },
      ]);
    } else {
      decorationsRef.current = editor.deltaDecorations(decorationsRef.current, []);
    }
  }, [errorLine]);

  return (
    <div className="lc-editor-panel">
      <div className="lc-panel-header">
        <div className="row-actions" style={{ gap: "10px" }}>
          <span className="lc-header-title">Code</span>
          <select
            className="lc-lang-select"
            value={isSql ? "sql" : "python"}
            disabled
            aria-label="Language"
          >
            <option value="python">Python</option>
            <option value="sql">SQL</option>
          </select>
        </div>
        <div className="row-actions" style={{ gap: "8px" }}>
          <button
            type="button"
            className="lc-icon-btn"
            onClick={() => onChange("")}
            title="Clear editor"
          >
            Clear
          </button>
          {canReset && (
            <button
              type="button"
              className="lc-icon-btn"
              onClick={onResetStarter}
              title="Reset to starter code"
            >
              Reset Code
            </button>
          )}
          <span className="stdin-note">Ctrl+Enter to Run</span>
        </div>
      </div>

      <div className="lc-monaco-container">
        <Editor
          height="100%"
          language={isSql ? "sql" : "python"}
          theme="vs-dark"
          value={code}
          onChange={(val) => onChange(val ?? "")}
          onMount={handleMount}
          options={{
            fontSize: 14,
            tabSize: isSql ? 2 : 4,
            insertSpaces: true,
            automaticLayout: true,
            minimap: { enabled: false },
            scrollBeyondLastLine: false,
            autoClosingBrackets: "always",
            autoClosingQuotes: "always",
            lineNumbers: "on",
            renderLineHighlight: "line",
            padding: { top: 12, bottom: 12 },
          }}
        />
      </div>
    </div>
  );
}
