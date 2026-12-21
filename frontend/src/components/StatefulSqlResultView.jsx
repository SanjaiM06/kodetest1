import SqlTableView from "./SqlTableView";

export default function StatefulSqlResultView({
  activeTab,
  running,
  result,
  errorMessage,
}) {
  if (running) {
    return (
      <div className="output-placeholder">
        Executing SQL script in isolated database...
      </div>
    );
  }

  if (activeTab === "messages") {
    if (errorMessage) return <pre className="output-error">{errorMessage}</pre>;
    if (!result) {
      return (
        <div className="output-placeholder">
          Run or Submit your SQL script to view statement execution messages.
        </div>
      );
    }
    return (
      <div>
        {result.global_error && (
          <pre className="output-error" style={{ marginBottom: "10px" }}>
            {result.global_error}
          </pre>
        )}
        {result.statement_messages?.length > 0 ? (
          <div style={{ display: "flex", flexDirection: "column", gap: "6px" }}>
            {result.statement_messages.map((msg, mIdx) => {
              const isErrMsg = msg.toLowerCase().includes("error");
              return (
                <div
                  key={mIdx}
                  className="stat-box"
                  style={{
                    padding: "8px 10px",
                    fontSize: "13px",
                    borderColor: isErrMsg ? "#e74c3c" : "var(--border-color)",
                    color: isErrMsg ? "#f87171" : "var(--text-main)",
                  }}
                >
                  {msg}
                </div>
              );
            })}
          </div>
        ) : (
          <div className="output-placeholder">No statement messages recorded.</div>
        )}
      </div>
    );
  }

  if (activeTab === "database") {
    if (errorMessage) return <pre className="output-error">{errorMessage}</pre>;
    if (!result) {
      return (
        <div className="output-placeholder">
          Run or Submit your SQL script to inspect created tables and their final contents.
        </div>
      );
    }
    if (result.stateful_tables?.length > 0) {
      return (
        <div>
          <div className="lc-kv-label" style={{ marginBottom: "8px" }}>
            Final Database Tables ({result.stateful_tables.length})
          </div>
          {result.stateful_tables.map((tbl, tIdx) => (
            <SqlTableView
              key={tIdx}
              title={`Table: ${tbl.table_name} (${tbl.rows?.length ?? 0} row${(tbl.rows?.length ?? 0) === 1 ? "" : "s"})`}
              columns={tbl.columns}
              rows={tbl.rows}
            />
          ))}
        </div>
      );
    }
    return <div className="output-placeholder">No tables exist in the database yet.</div>;
  }

  if (errorMessage) return <pre className="output-error">{errorMessage}</pre>;
  if (!result) {
    return (
      <div className="output-placeholder">
        Fresh empty SQL database per Run/Submit. Write your DDL/DML/SELECT statements in order and click Run to see query outputs.
      </div>
    );
  }

  return (
    <div>
      <div className="lc-result-summary">
        <span className={`lc-status-heading ${result.is_error ? "err" : "ok"}`}>
          {result.status_label || result.status_description}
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
            Hidden Checks: {result.hidden_passed} / {result.hidden_total} Passed
          </span>
        )}
      </div>

      {result.global_error && (
        <pre className="output-error" style={{ marginBottom: "10px" }}>
          {result.global_error}
        </pre>
      )}

      {result.validation_results?.length > 0 && (
        <div style={{ marginBottom: "12px" }}>
          <div className="lc-kv-label" style={{ marginBottom: "6px" }}>
            Validation Checks
          </div>
          {result.validation_results.map((vr, vIdx) => (
            <div
              key={vIdx}
              className="stat-box"
              style={{
                marginBottom: "6px",
                padding: "8px 10px",
                borderColor: vr.passed ? "#14b8a6" : "#e74c3c",
              }}
            >
              <div className="row-actions" style={{ justifyContent: "space-between" }}>
                <strong>{vr.label}</strong>
                <span className={`badge ${vr.passed ? "badge-teal" : "badge-red"}`}>
                  {vr.passed ? `Passed (${vr.points}/${vr.max_points})` : "Failed"}
                </span>
              </div>
            </div>
          ))}
        </div>
      )}

      {result.query_results?.length > 0 ? (
        <div style={{ marginBottom: "12px" }}>
          <div className="lc-kv-label" style={{ marginBottom: "6px" }}>
            Query Output ({result.query_results.length})
          </div>
          {result.query_results.map((qr, qIdx) => (
            <SqlTableView
              key={qIdx}
              title={`Result #${qIdx + 1} (${qr.rows?.length ?? 0} row${(qr.rows?.length ?? 0) === 1 ? "" : "s"})`}
              columns={qr.columns}
              rows={qr.rows}
            />
          ))}
        </div>
      ) : (
        !result.is_error && (
          <div className="output-placeholder">
            Script executed successfully. No SELECT query results returned. Check the Messages or Database tab for details.
          </div>
        )
      )}
    </div>
  );
}
