import SqlTableView from "./SqlTableView";

export default function QuestionDescriptionPanel({ question, index = 0 }) {
  if (!question) return null;

  const difficulty = question.difficulty || "Medium";
  const diffClass =
    difficulty === "Easy"
      ? "diff-easy"
      : difficulty === "Hard"
        ? "diff-hard"
        : "diff-medium";

  const isSql = (question.language || "python") === "sql";
  const isStatefulSql = isSql && question.sql_execution_mode === "stateful_database_task";
  const isFunction = !isSql && (question.execution_mode || "function") === "function";
  const publicCases = question.public_test_cases || [];
  const sqlSchema = question.sql_schema || [];

  const sc = question.structured_content || null;
  const hasStructured =
    sc &&
    ((sc.overview && sc.overview.length > 0) ||
      (sc.tables && sc.tables.length > 0) ||
      (sc.parts && sc.parts.length > 0) ||
      (sc.instructions && sc.instructions.length > 0));

  const matchedTableIndices = new Set();

  return (
    <div className="lc-description-pane">
      {/* A. Question Header */}
      <div className="lc-title-row">
        <h2 className="lc-question-title">
          {index + 1}. {question.title}
        </h2>
      </div>

      <div className="lc-badges-row">
        <span className={`lc-diff-badge ${diffClass}`}>{difficulty}</span>
        <span className="badge badge-blue">{question.points} Points</span>
        <span className="badge badge-teal">{isSql ? "SQL" : "Python"}</span>
        {!isSql && isFunction && question.function_name && (
          <span className="lc-sig-badge">
            def {question.function_name}(
            {(question.function_params || []).map((p) => p.name).join(", ")})
            {question.return_type ? ` -> ${question.return_type}` : ""}
          </span>
        )}
      </div>

      {isStatefulSql && (
        <div className="lc-empty-db-note">
          <strong>Empty Database Mode:</strong> The database starts completely empty. Write SQL
          statements to create the required tables, insert records, and run all tasks in order.
        </div>
      )}

      {/* B. Structured Overview & Parts */}
      {hasStructured ? (
        <>
          {sc.overview?.length > 0 && (
            <div className="lc-section">
              {sc.overview.map((para, pIdx) => (
                <p key={pIdx} className="lc-paragraph">
                  {para}
                </p>
              ))}
            </div>
          )}

          {sc.parts?.length > 0 && (
            <div className="lc-section">
              {sc.parts.map((part, pIdx) => {
                const partTables = (sc.tables || [])
                  .map((t, tIdx) => ({ t, tIdx }))
                  .filter(({ t }) => t.title && part.title && t.title.toLowerCase() === part.title.toLowerCase());
                partTables.forEach(({ tIdx }) => matchedTableIndices.add(tIdx));

                return (
                  <div key={pIdx} className="lc-part-card">
                    <h3 className="lc-part-title">{part.title}</h3>
                    {part.description && (
                      <p className="lc-paragraph" style={{ whiteSpace: "pre-wrap" }}>
                        {part.description}
                      </p>
                    )}
                    {partTables.map(({ t, tIdx }) => (
                      <div key={tIdx} style={{ marginTop: "8px", marginBottom: "8px" }}>
                        <SqlTableView columns={t.columns || []} rows={t.rows || []} />
                      </div>
                    ))}
                    {part.items?.length > 0 && (
                      <ul className="lc-task-list">
                        {part.items.map((item, iIdx) => (
                          <li key={iIdx}>{item}</li>
                        ))}
                      </ul>
                    )}
                  </div>
                );
              })}
            </div>
          )}

          {(sc.tables || [])
            .map((t, tIdx) => ({ t, tIdx }))
            .filter(({ tIdx }) => !matchedTableIndices.has(tIdx))
            .map(({ t, tIdx }) => (
              <div key={tIdx} className="lc-section">
                <h4 className="lc-section-heading">{t.title || "Table"}</h4>
                <SqlTableView columns={t.columns || []} rows={t.rows || []} />
              </div>
            ))}
        </>
      ) : (
        <>
          {question.description && <p className="lc-paragraph">{question.description}</p>}
          {question.problem_statement && (
            <div className="lc-section">
              <div className="lc-paragraph" style={{ whiteSpace: "pre-wrap" }}>
                {question.problem_statement}
              </div>
            </div>
          )}
        </>
      )}

      {/* Read-Only SQL Schema & Sample Data */}
      {isSql && !isStatefulSql && sqlSchema.length > 0 && (
        <div className="lc-section">
          <h4 className="lc-section-heading">Database Schema &amp; Sample Data</h4>
          {sqlSchema.map((tbl, tIdx) => (
            <div key={tIdx} className="lc-example-block">
              <div className="lc-example-title">
                Table: <code>{tbl.table_name}</code>
              </div>
              <div className="lc-badges-row" style={{ marginBottom: "8px" }}>
                {(tbl.columns || []).map((col, cIdx) => (
                  <span
                    key={cIdx}
                    className="badge badge-blue"
                    style={{ fontFamily: "Consolas, monospace" }}
                  >
                    {col.name}: {col.type}
                  </span>
                ))}
              </div>
              <SqlTableView columns={tbl.columns || []} rows={tbl.sample_rows || []} />
            </div>
          ))}
        </div>
      )}

      {isSql && !isStatefulSql && publicCases.length > 0 && publicCases[0]?.sql_expected?.columns?.length > 0 && (
        <div className="lc-section">
          <h4 className="lc-section-heading">Expected Output (Example 1):</h4>
          <SqlTableView
            columns={publicCases[0].sql_expected.columns}
            rows={publicCases[0].sql_expected.rows || []}
          />
        </div>
      )}

      {/* Python Standard I/O Input/Output Format */}
      {!isSql && !isFunction && (question.input_format || question.output_format) && (
        <div className="lc-section">
          {question.input_format && (
            <>
              <h4 className="lc-section-heading">Input Format</h4>
              <p className="lc-paragraph" style={{ whiteSpace: "pre-wrap" }}>
                {question.input_format}
              </p>
            </>
          )}
          {question.output_format && (
            <>
              <h4 className="lc-section-heading">Output Format</h4>
              <p className="lc-paragraph" style={{ whiteSpace: "pre-wrap" }}>
                {question.output_format}
              </p>
            </>
          )}
        </div>
      )}

      {/* Python Function Examples */}
      {isFunction && publicCases.length > 0 && (
        <div className="lc-section">
          {publicCases.map((tc, idx) => (
            <div key={idx} className="lc-example-block">
              <div className="lc-example-title">Example {idx + 1}:</div>
              <div className="lc-example-card">
                <div>
                  <strong>Input:</strong>{" "}
                  <code>
                    {tc.input_args && typeof tc.input_args === "object" && !Array.isArray(tc.input_args)
                      ? Object.entries(tc.input_args)
                          .map(([k, v]) => `${k} = ${JSON.stringify(v)}`)
                          .join(", ")
                      : JSON.stringify(tc.input_args)}
                  </code>
                </div>
                <div>
                  <strong>Output:</strong> <code>{JSON.stringify(tc.expected_output)}</code>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}

      {!isSql && !isFunction && (question.sample_input || question.sample_output) && (
        <div className="lc-section">
          <div className="lc-example-block">
            <div className="lc-example-title">Example 1:</div>
            <div className="lc-example-card">
              <div>
                <strong>Input:</strong>
                <pre className="lc-inline-pre">{question.sample_input || "(empty)"}</pre>
              </div>
              <div>
                <strong>Output:</strong>
                <pre className="lc-inline-pre">{question.sample_output || "(empty)"}</pre>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* G. Instructions & Constraints */}
      {hasStructured && sc.instructions?.length > 0 ? (
        <div className="lc-instructions-card">
          <h4 className="lc-section-heading">Important Instructions &amp; Constraints</h4>
          <ul className="lc-constraints-list">
            {sc.instructions.map((line, i) => (
              <li key={i}>{line}</li>
            ))}
          </ul>
        </div>
      ) : (
        question.constraints && (
          <div className="lc-instructions-card">
            <h4 className="lc-section-heading">Constraints:</h4>
            <ul className="lc-constraints-list">
              {question.constraints
                .split("\n")
                .map((line) => line.trim())
                .filter(Boolean)
                .map((line, i) => (
                  <li key={i}>
                    <code>{line}</code>
                  </li>
                ))}
            </ul>
          </div>
        )
      )}
    </div>
  );
}
