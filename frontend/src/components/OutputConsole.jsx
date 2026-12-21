export default function OutputConsole({
  executionMode = "stdio",
  showStdin = true,
  stdin = "",
  onStdinChange,
  running,
  result,
  errorMessage,
}) {
  const isFunctionMode = executionMode === "function";

  return (
    <div className="compiler-panel output-panel">
      <div className="panel-header">
        <span>{isFunctionMode ? "Testcase Results (Judge0)" : "Execution Console (Judge0)"}</span>
        {result && (
          <div className="exec-meta">
            <span className={`status-badge ${result.is_error ? "err" : "ok"}`}>
              {result.status_description}
            </span>
            {result.time !== null && result.time !== undefined && (
              <span>{result.time}s</span>
            )}
            {result.memory !== null && result.memory !== undefined && (
              <span>{result.memory} KB</span>
            )}
          </div>
        )}
      </div>

      {showStdin && !isFunctionMode && (
        <div className="stdin-section">
          <div className="stdin-header">
            <label htmlFor="stdinInput">Standard Input (stdin)</label>
            <span className="stdin-note">
              Non-interactive: provide all input() lines before clicking Run
            </span>
          </div>
          <textarea
            id="stdinInput"
            className="stdin-textarea"
            spellCheck={false}
            value={stdin}
            onChange={(e) => onStdinChange?.(e.target.value)}
            placeholder="Optional input lines for input() calls..."
          />
        </div>
      )}

      <div className="output-box" id="outputBox" tabIndex={0}>
        {running ? (
          <span className="output-placeholder">Executing via Judge0...</span>
        ) : errorMessage ? (
          <pre className="output-error">{errorMessage}</pre>
        ) : result ? (
          isFunctionMode ? (
            <div>
              {result.global_error && (
                <pre className="output-error" style={{ marginBottom: "10px" }}>
                  {result.global_error}
                </pre>
              )}

              {result.hidden_total > 0 && (
                <div style={{ marginBottom: "10px" }}>
                  <span
                    className={`badge ${
                      result.hidden_passed === result.hidden_total ? "badge-teal" : "badge-amber"
                    }`}
                  >
                    Hidden Test Cases: {result.hidden_passed} / {result.hidden_total} Passed
                  </span>
                </div>
              )}

              {result.public_results?.length > 0 ? (
                result.public_results.map((tc) => (
                  <div
                    key={tc.index}
                    className="stat-box"
                    style={{
                      marginBottom: "8px",
                      padding: "10px 12px",
                      borderColor: tc.passed ? "#14b8a6" : "#e74c3c",
                    }}
                  >
                    <div className="row-actions" style={{ justifyContent: "space-between", marginBottom: "6px" }}>
                      <strong>Case {tc.index + 1}</strong>
                      <span className={`badge ${tc.passed ? "badge-teal" : "badge-red"}`}>
                        {tc.passed ? "Passed" : "Failed"}
                      </span>
                    </div>
                    <div style={{ fontSize: "12.5px" }}>
                      <div>
                        <span style={{ color: "var(--text-muted)" }}>Input: </span>
                        <code>{JSON.stringify(tc.input_args)}</code>
                      </div>
                      <div>
                        <span style={{ color: "var(--text-muted)" }}>Expected: </span>
                        <code>{JSON.stringify(tc.expected_output)}</code>
                      </div>
                      <div>
                        <span style={{ color: "var(--text-muted)" }}>Output: </span>
                        <code>{JSON.stringify(tc.actual_output)}</code>
                      </div>
                      {tc.stdout && (
                        <div>
                          <span style={{ color: "var(--text-muted)" }}>Stdout: </span>
                          <code>{tc.stdout}</code>
                        </div>
                      )}
                      {tc.error && (
                        <pre className="output-error" style={{ marginTop: "6px" }}>
                          {tc.error}
                        </pre>
                      )}
                    </div>
                  </div>
                ))
              ) : (
                !result.global_error &&
                !result.hidden_total && (
                  <span className="output-placeholder">{result.status_description}</span>
                )
              )}
            </div>
          ) : (
            <>
              {result.stdout && <pre className="output-stdout">{result.stdout}</pre>}
              {result.stderr && <pre className="output-error">{result.stderr}</pre>}
              {result.compile_output && (
                <pre className="output-error">{result.compile_output}</pre>
              )}
              {!result.stdout && !result.stderr && !result.compile_output && (
                <span className="output-placeholder">(No output produced)</span>
              )}
              <div className="output-finished">&gt;&gt;&gt; Program execution finished.</div>
            </>
          )
        ) : (
          <span className="output-placeholder">
            {isFunctionMode
              ? "Click Run to test against public test cases, or Submit Answer to evaluate all test cases."
              : "Output will appear here..."}
          </span>
        )}
      </div>
    </div>
  );
}
