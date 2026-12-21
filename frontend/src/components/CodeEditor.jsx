import { useMemo, useRef } from "react";

export default function CodeEditor({ code, onChange, onRunShortcut, textareaRef }) {
  const lineNumbersRef = useRef(null);

  const lineNumbersText = useMemo(() => {
    const lineCount = Math.max(1, code.split("\n").length);
    return Array.from({ length: lineCount }, (_, idx) => idx + 1).join("\n");
  }, [code]);

  const handleScroll = (e) => {
    if (lineNumbersRef.current) {
      lineNumbersRef.current.scrollTop = e.target.scrollTop;
    }
  };

  const handleKeyDown = (e) => {
    const el = e.target;

    if ((e.ctrlKey || e.metaKey) && e.key === "Enter") {
      e.preventDefault();
      if (onRunShortcut) onRunShortcut();
      return;
    }

    if (e.key === "Enter") {
      e.preventDefault();
      const start = el.selectionStart;
      const end = el.selectionEnd;
      const textBefore = code.slice(0, start);
      const currentLine = textBefore.slice(textBefore.lastIndexOf("\n") + 1);
      const indentMatch = currentLine.match(/^\s*/);
      let indent = indentMatch ? indentMatch[0] : "";

      if (/:\s*$/.test(currentLine.trim())) {
        indent += "    ";
      }

      const insertText = "\n" + indent;
      const nextValue = code.slice(0, start) + insertText + code.slice(end);
      onChange(nextValue);

      requestAnimationFrame(() => {
        if (el) {
          const nextPos = start + insertText.length;
          el.selectionStart = nextPos;
          el.selectionEnd = nextPos;
        }
      });
    } else if (e.key === "Tab") {
      e.preventDefault();
      const start = el.selectionStart;
      const end = el.selectionEnd;
      const nextValue = code.slice(0, start) + "    " + code.slice(end);
      onChange(nextValue);

      requestAnimationFrame(() => {
        if (el) {
          const nextPos = start + 4;
          el.selectionStart = nextPos;
          el.selectionEnd = nextPos;
        }
      });
    }
  };

  return (
    <div className="compiler-panel editor-panel">
      <div className="panel-header">
        <span>Python Code Editor</span>
        <span className="stdin-note">Ctrl+Enter to Run</span>
      </div>
      <div className="editor-wrapper">
        <div className="line-numbers" ref={lineNumbersRef} aria-hidden="true">
          {lineNumbersText}
        </div>
        <textarea
          ref={textareaRef}
          id="codeEditor"
          className="code-editor-textarea"
          spellCheck={false}
          value={code}
          onChange={(e) => onChange(e.target.value)}
          onScroll={handleScroll}
          onKeyDown={handleKeyDown}
          placeholder={"# Write your Python code here...\nname = input('Enter your name: ')\nprint('Hello', name)"}
        />
      </div>
    </div>
  );
}
