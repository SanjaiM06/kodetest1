import { useEffect, useState } from "react";
import SqlTableView from "./SqlTableView";
import StatefulSqlResultView from "./StatefulSqlResultView";

export default function LeetCodeTestPanel({
  language = "python",
  executionMode = "function",
  sqlExecutionMode = "read_only_query",
  publicTestCases = [],
  sqlSchema = [],
  stdin = "",
  onStdinChange,
  running = false,
  result = null,
  errorMessage = "",
}) {
  const [activeTab, setActiveTab] = useState("testcase");
  const [selectedCaseIdx, setSelectedCaseIdx] = useState(0);

  const isSql = language === "sql";
  const isStatefulSql =
    isSql &&
    (sqlExecutionMode === "stateful_database_task" ||
      result?.execution_mode === "sql_stateful");
  const isFunction = !isSql && executionMode === "function";

  useEffect(() => {
    if (isStatefulSql) {
      if (running || result || errorMessage || activeTab === "testcase" || activeTab === "result") {
        setActiveTab("output");
      }
    } else if (running || result || errorMessage) {
      setActiveTab("result");
      setSelectedCaseIdx(0);
    } else if (activeTab === "output" || activeTab === "messages" || activeTab === "database") {
      setActiveTab("testcase");
    }
  }, [isStatefulSql, running, result, errorMessage]);

  const publicResults = result?.public_results || [];
  const activePublicCase = publicTestCases[selectedCaseIdx] || publicTestCases[0];
  const activeResultCase = publicResults[selectedCaseIdx] || publicResults[0];

  return (
    <div className="lc-test-panel">
      <div className="lc-panel-header">
        <div className="lc-tabs">
          {isStatefulSql ? (
            <>
              <button
                type="button"
                className={`lc-tab-btn ${activeTab === "output" ? "active" : ""}`}
                onClick={() => setActiveTab("output")}
              >
                Output
              </button>
              <button
                type="button"
                className={`lc-tab-btn ${activeTab === "messages" ? "active" : ""}`}
                onClick={() => setActiveTab("messages")}
              >
                Messages
                {result?.statement_messages?.length > 0 ? ` (${result.statement_messages.length})` : ""}
              </button>
              <button
                type="button"
                className={`lc-tab-btn ${activeTab === "database" ? "active" : ""}`}
                onClick={() => setActiveTab("database")}
              >
                Database
                {result?.stateful_tables?.length > 0 ? ` (${result.stateful_tables.length})` : ""}
              </button>
            </>
          ) : (
            <>
              <button
                type="button"
                className={`lc-tab-btn ${activeTab === "testcase" ? "active" : ""}`}
                onClick={() => setActiveTab("testcase")}
              >
                Testcase
              </button>
              <button
                type="button"
                className={`lc-tab-btn ${activeTab === "result" ? "active" : ""}`}
                onClick={() => setActiveTab("result")}
              >
                Test Result
              </button>
            </>
          )}
        </div>

        {result && (activeTab === "result" || isStatefulSql) && (
          <div className="exec-meta">
            {result.time !== null && result.time !== undefined && (
              <span>Runtime: {result.time}s</span>
            )}
            {result.memory !== null && result.memory !== undefined && (
              <span>Memory: {result.memory} KB</span>
            )}
          </div>
        )}
      </div>

      <div className="lc-test-body">
        {isStatefulSql ? (
          <StatefulSqlResultView
            activeTab={activeTab}
            running={running}
            result={result}
            errorMessage={errorMessage}
          />
        ) : activeTab === "testcase" ? (
          isSql ? (
            publicTestCases.length === 0 ? (
              <div className="output-placeholder">
                No public SQL test cases configured. Click Submit to evaluate against hidden test cases.
              </div>
            ) : (
              <div>
                <div className="lc-case-pills">
                  {publicTestCases.map((_, idx) => (
                    <button
                      key={idx}
                      type="button"
                      className={`lc-case-pill ${selectedCaseIdx === idx ? "active" : ""}`}
                      onClick={() => setSelectedCaseIdx(idx)}
                    >
                      Case {idx + 1}
                    </button>
                  ))}
                </div>
                {activePublicCase && (
                  <div className="lc-case-details">
                    {(activePublicCase.sql_seed?.length > 0
                      ? activePublicCase.sql_seed
                      : sqlSchema
                    ).map((tbl, tIdx) => {
                      const schemaTbl = sqlSchema.find((s) => s.table_name === tbl.table_name);
                      const cols = tbl.columns || schemaTbl?.columns || [];
                      const rows = tbl.rows ?? tbl.sample_rows ?? [];
                      return (
                        <SqlTableView
                          key={tIdx}
                          title={`Input Table: ${tbl.table_name}`}
                          columns={cols}
                          rows={rows}
                        />
                      );
                    })}
                    {activePublicCase.sql_expected?.columns?.length > 0 && (
                      <SqlTableView
                        title="Expected Output"
                        columns={activePublicCase.sql_expected.columns}
                        rows={activePublicCase.sql_expected.rows || []}
                      />
                    )}
                  </div>
                )}
              </div>
            )
          ) : isFunction ? (
            publicTestCases.length === 0 ? (
              <div className="output-placeholder">
                No public test cases configured. Click Submit to evaluate against hidden test cases.
              </div>
            ) : (
              <div>
                <div className="lc-case-pills">
                  {publicTestCases.map((_, idx) => (
                    <button
                      key={idx}
                      type="button"
                      className={`lc-case-pill ${selectedCaseIdx === idx ? "active" : ""}`}
                      onClick={() => setSelectedCaseIdx(idx)}
                    >
                      Case {idx + 1}
                    </button>
                  ))}
                </div>
                {activePublicCase && (
                  <div className="lc-case-details">
                    <div className="lc-kv-box">
                      <div className="lc-kv-label">Input</div>
                      <pre className="lc-kv-value">
                        {activePublicCase.input_args &&
                        typeof activePublicCase.input_args === "object" &&
                        !Array.isArray(activePublicCase.input_args)
                          ? Object.entries(activePublicCase.input_args)
                              .map(([k, v]) => `${k} = ${JSON.stringify(v)}`)
                              .join("\n")
                          : JSON.stringify(activePublicCase.input_args)}
                      </pre>
                    </div>
                    <div className="lc-kv-box">
                      <div className="lc-kv-label">Expected Output</div>
                      <pre className="lc-kv-value">
                        {JSON.stringify(activePublicCase.expected_output)}
                      </pre>
                    </div>
                  </div>
                )}
              </div>
            )
          ) : (
            <div className="lc-kv-box">
              <div className="lc-kv-label">Standard Input (stdin)</div>
              <textarea
                id="stdinInput"
                className="stdin-textarea"
                spellCheck={false}
                value={stdin}
                onChange={(e) => onStdinChange?.(e.target.value)}
                placeholder="Optional input lines for input() calls..."
              />
            </div>
          )
        ) : running ? (
          <div className="output-placeholder">
            {isSql ? "Executing SQL query in isolated database..." : "Executing via Judge0..."}
          </div>
        ) : errorMessage ? (
          <pre className="output-error">{errorMessage}</pre>
        ) : !result ? (
          <div className="output-placeholder">
            Click Run to execute public test cases, or Submit to evaluate all test cases.
          </div>
        ) : isSql ? (
          <div>
            <div className="lc-result-summary">
              <span className={`lc-status-heading ${result.is_error ? "err" : "ok"}`}>
                {result.status_description}
              </span>
              {result.hidden_total > 0 && (
                <span
                  className={`badge ${
                    result.hidden_passed === result.hidden_total ? "badge-teal" : "badge-amber"
                  }`}
                >
                  Hidden Cases: {result.hidden_passed} / {result.hidden_total} Passed
                </span>
              )}
            </div>

            {publicResults.length > 0 && (
              <>
                <div className="lc-case-pills">
                  {publicResults.map((tc, idx) => (
                    <button
                      key={idx}
                      type="button"
                      className={`lc-case-pill ${selectedCaseIdx === idx ? "active" : ""}`}
                      onClick={() => setSelectedCaseIdx(idx)}
                    >
                      <span className={`lc-dot ${tc.passed ? "ok" : "err"}`} />
                      Case {idx + 1}
                    </button>
                  ))}
                </div>

                {activeResultCase && (
                  <div className="lc-case-details">
                    {activeResultCase.error && (
                      <pre className="output-error">{activeResultCase.error}</pre>
                    )}
                    {activeResultCase.actual_table && (
                      <SqlTableView
                        title="Actual Output"
                        columns={activeResultCase.actual_table.columns}
                        rows={activeResultCase.actual_table.rows}
                      />
                    )}
                    {activeResultCase.expected_table && (
                      <SqlTableView
                        title="Expected Output"
                        columns={activeResultCase.expected_table.columns}
                        rows={activeResultCase.expected_table.rows}
                      />
                    )}
                  </div>
                )}
              </>
            )}
          </div>
        ) : isFunction ? (
          <div>
            <div className="lc-result-summary">
              <span className={`lc-status-heading ${result.is_error ? "err" : "ok"}`}>
                {result.status_description}
              </span>
              {result.error_line && (
                <span className="badge badge-red">Line {result.error_line}</span>
              )}
              {result.hidden_total > 0 && (
                <span
                  className={`badge ${
                    result.hidden_passed === result.hidden_total ? "badge-teal" : "badge-amber"
                  }`}
                >
                  Hidden Cases: {result.hidden_passed} / {result.hidden_total} Passed
                </span>
              )}
            </div>

            {result.global_error && (
              <pre className="output-error" style={{ marginBottom: "10px" }}>
                {result.global_error}
              </pre>
            )}

            {publicResults.length > 0 && (
              <>
                <div className="lc-case-pills">
                  {publicResults.map((tc, idx) => (
                    <button
                      key={idx}
                      type="button"
                      className={`lc-case-pill ${selectedCaseIdx === idx ? "active" : ""}`}
                      onClick={() => setSelectedCaseIdx(idx)}
                    >
                      <span className={`lc-dot ${tc.passed ? "ok" : "err"}`} />
                      Case {idx + 1}
                    </button>
                  ))}
                </div>

                {activeResultCase && (
                  <div className="lc-case-details">
                    <div className="lc-kv-box">
                      <div className="lc-kv-label">Input</div>
                      <pre className="lc-kv-value">
                        {activeResultCase.input_args &&
                        typeof activeResultCase.input_args === "object" &&
                        !Array.isArray(activeResultCase.input_args)
                          ? Object.entries(activeResultCase.input_args)
                              .map(([k, v]) => `${k} = ${JSON.stringify(v)}`)
                              .join("\n")
                          : JSON.stringify(activeResultCase.input_args)}
                      </pre>
                    </div>
                    <div className="lc-kv-box">
                      <div className="lc-kv-label">Output</div>
                      <pre
                        className={`lc-kv-value ${
                          activeResultCase.passed ? "ok-text" : "err-text"
                        }`}
                      >
                        {JSON.stringify(activeResultCase.actual_output)}
                      </pre>
                    </div>
                    <div className="lc-kv-box">
                      <div className="lc-kv-label">Expected</div>
                      <pre className="lc-kv-value">
                        {JSON.stringify(activeResultCase.expected_output)}
                      </pre>
                    </div>
                    {activeResultCase.stdout && (
                      <div className="lc-kv-box">
                        <div className="lc-kv-label">Stdout</div>
                        <pre className="lc-kv-value">{activeResultCase.stdout}</pre>
                      </div>
                    )}
                    {activeResultCase.error && (
                      <div className="lc-kv-box">
                        <div className="lc-kv-label">
                          Error {activeResultCase.error_line ? `(Line ${activeResultCase.error_line})` : ""}
                        </div>
                        <pre className="output-error">{activeResultCase.error}</pre>
                      </div>
                    )}
                  </div>
                )}
              </>
            )}
          </div>
        ) : (
          <div>
            <div className="lc-result-summary">
              <span className={`lc-status-heading ${result.is_error ? "err" : "ok"}`}>
                {result.status_description}
              </span>
              {result.error_line && (
                <span className="badge badge-red">Line {result.error_line}</span>
              )}
            </div>
            {result.stdout && <pre className="output-stdout">{result.stdout}</pre>}
            {result.stderr && <pre className="output-error">{result.stderr}</pre>}
            {result.compile_output && (
              <pre className="output-error">{result.compile_output}</pre>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
