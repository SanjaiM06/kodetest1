import { useCallback, useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import Navbar from "../components/Navbar";
import PdfDraftReviewSection from "../components/PdfDraftReviewSection";
import QuestionDescriptionPanel from "../components/QuestionDescriptionPanel";
import { useAuth } from "../context/AuthContext";
import { api } from "../services/api";

const DEFAULT_SQL_SCHEMA = [
  {
    table_name: "employees",
    columns: [
      { name: "id", type: "INTEGER" },
      { name: "name", type: "TEXT" },
      { name: "department", type: "TEXT" },
      { name: "salary", type: "INTEGER" },
    ],
    sample_rows: [
      [1, "Arun", "IT", 60000],
      [2, "Bala", "HR", 45000],
      [3, "Kumar", "IT", 75000],
    ],
  },
];

const EMPTY_QUESTION = {
  title: "",
  difficulty: "Medium",
  language: "python",
  description: "",
  problem_statement: "",
  input_format: "",
  output_format: "",
  constraints: "",
  sample_input: "",
  sample_output: "",
  execution_mode: "function",
  function_name: "second_largest",
  function_params: [{ name: "nums", type: "list[int]" }],
  return_type: "int",
  starter_code: "",
  sql_schema: DEFAULT_SQL_SCHEMA,
  sql_execution_mode: "read_only_query",
  sql_validation_rules: [
    {
      type: "table_exists",
      label: "Create students table",
      table_name: "students",
      column_name: "",
      expected_count: 0,
      query: "",
      expected: null,
      require_order: false,
      points: 2,
      is_hidden: false,
    },
  ],
  sql_require_order: false,
  sql_time_limit_ms: 2000,
  points: 10,
  test_cases: [
    {
      input_args_str: '{"nums": [12, 35, 1, 10, 34, 1]}',
      expected_output_str: "34",
      input_data: "",
      sql_seed: [],
      sql_expected: { columns: ["name", "salary"], rows: [["Arun", 60000], ["Kumar", 75000]] },
      weight: 1,
      is_hidden: false,
    },
    {
      input_args_str: '{"nums": [7, 7, 7, 7]}',
      expected_output_str: "-1",
      input_data: "",
      sql_seed: [],
      sql_expected: { columns: ["name", "salary"], rows: [["Arun", 60000], ["Kumar", 75000]] },
      weight: 1,
      is_hidden: true,
    },
  ],
};

function safeStringify(val, fallback) {
  if (val === undefined) return fallback;
  try {
    return JSON.stringify(val);
  } catch {
    return fallback;
  }
}

function parseCellInput(raw) {
  const s = String(raw ?? "").trim();
  if (s === "" || s.toUpperCase() === "NULL") return null;
  if (/^-?\d+$/.test(s)) return parseInt(s, 10);
  if (/^-?\d+\.\d+$/.test(s)) return parseFloat(s);
  return raw;
}

export default function AssessmentBuilderPage() {
  const { assessmentId } = useParams();
  const navigate = useNavigate();
  const { profile, firebaseUser, getIdToken, logout } = useAuth();

  const [assessment, setAssessment] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [infoMsg, setInfoMsg] = useState("");
  const [mode, setMode] = useState("manual");

  const [editingId, setEditingId] = useState(null);
  const [qForm, setQForm] = useState(EMPTY_QUESTION);
  const [savingQ, setSavingQ] = useState(false);

  const [pdfFile, setPdfFile] = useState(null);
  const [extracting, setExtracting] = useState(false);
  const [pdfDrafts, setPdfDrafts] = useState([]);
  const [pdfWarnings, setPdfWarnings] = useState([]);
  const [previewQuestion, setPreviewQuestion] = useState(null);

  const loadAssessment = useCallback(async () => {
    try {
      const token = await getIdToken();
      if (!token) return;
      const data = await api.teacherGetAssessment(token, assessmentId);
      setAssessment(data);
    } catch (err) {
      setError(err.message || "Failed to load assessment.");
    } finally {
      setLoading(false);
    }
  }, [assessmentId, getIdToken]);

  useEffect(() => {
    loadAssessment();
  }, [loadAssessment]);

  const handleSaveQuestion = async (e) => {
    e.preventDefault();
    setError("");
    setInfoMsg("");
    if (!qForm.title.trim()) {
      setError("Question title is required.");
      return;
    }

    let parsedTestCases = [];
    try {
      parsedTestCases = qForm.test_cases.map((tc, idx) => {
        if (qForm.language === "sql") {
          return {
            input_args: {},
            expected_output: null,
            input_data: "",
            sql_seed: tc.sql_seed || [],
            sql_expected: tc.sql_expected || { columns: [], rows: [] },
            weight: Number(tc.weight) || 1,
            is_hidden: Boolean(tc.is_hidden),
          };
        }
        if (qForm.execution_mode === "function") {
          let inputArgs = {};
          let expectedOut = null;
          try {
            inputArgs = JSON.parse(tc.input_args_str || "{}");
          } catch {
            throw new Error(`Test Case #${idx + 1}: Input Arguments must be valid JSON.`);
          }
          try {
            expectedOut = JSON.parse(tc.expected_output_str || "null");
          } catch {
            throw new Error(`Test Case #${idx + 1}: Expected Return Value must be valid JSON.`);
          }
          return {
            input_args: inputArgs,
            expected_output: expectedOut,
            weight: Number(tc.weight) || 1,
            is_hidden: Boolean(tc.is_hidden),
            input_data: "",
          };
        }
        return {
          input_data: tc.input_data || "",
          expected_output: tc.expected_output_str || "",
          weight: Number(tc.weight) || 1,
          is_hidden: Boolean(tc.is_hidden),
          input_args: {},
        };
      });
    } catch (parseErr) {
      setError(parseErr.message);
      return;
    }

    setSavingQ(true);
    try {
      const token = await getIdToken();
      const payload = {
        title: qForm.title,
        difficulty: qForm.difficulty || "Medium",
        language: qForm.language || "python",
        description: qForm.description,
        problem_statement: qForm.problem_statement,
        input_format: qForm.input_format,
        output_format: qForm.output_format,
        constraints: qForm.constraints,
        sample_input: qForm.sample_input,
        sample_output: qForm.sample_output,
        execution_mode: qForm.execution_mode,
        function_name: qForm.function_name,
        function_params: qForm.function_params.filter((p) => p.name.trim()),
        return_type: qForm.return_type,
        starter_code: qForm.starter_code,
        sql_schema:
          qForm.language === "sql" && qForm.sql_execution_mode === "read_only_query"
            ? qForm.sql_schema
            : [],
        sql_execution_mode: qForm.sql_execution_mode || "read_only_query",
        sql_validation_rules:
          qForm.language === "sql" && qForm.sql_execution_mode === "stateful_database_task"
            ? qForm.sql_validation_rules
            : [],
        sql_require_order: Boolean(qForm.sql_require_order),
        sql_time_limit_ms: Number(qForm.sql_time_limit_ms) || 2000,
        points: Number(qForm.points) || 10,
        test_cases:
          qForm.language === "sql" && qForm.sql_execution_mode === "stateful_database_task"
            ? []
            : parsedTestCases,
      };
      if (editingId) {
        await api.teacherUpdateQuestion(token, assessmentId, editingId, payload);
        setInfoMsg("Question updated.");
      } else {
        await api.teacherAddQuestion(token, assessmentId, payload);
        setInfoMsg("Question added.");
      }
      setEditingId(null);
      setQForm(EMPTY_QUESTION);
      await loadAssessment();
    } catch (err) {
      setError(err.message || "Could not save question.");
    } finally {
      setSavingQ(false);
    }
  };

  const handleEditQuestion = (q) => {
    setMode("manual");
    setEditingId(q.id);
    setQForm({
      title: q.title,
      difficulty: q.difficulty || "Medium",
      language: q.language || "python",
      description: q.description,
      problem_statement: q.problem_statement,
      input_format: q.input_format,
      output_format: q.output_format,
      constraints: q.constraints,
      sample_input: q.sample_input,
      sample_output: q.sample_output,
      execution_mode: q.execution_mode || "function",
      function_name: q.function_name || "solve",
      function_params: q.function_params?.length
        ? q.function_params
        : [{ name: "nums", type: "list[int]" }],
      return_type: q.return_type || "Any",
      starter_code: q.starter_code || "",
      sql_schema: q.sql_schema?.length ? q.sql_schema : DEFAULT_SQL_SCHEMA,
      sql_execution_mode: q.sql_execution_mode || "read_only_query",
      sql_validation_rules: q.sql_validation_rules?.length
        ? q.sql_validation_rules
        : EMPTY_QUESTION.sql_validation_rules,
      sql_require_order: Boolean(q.sql_require_order),
      sql_time_limit_ms: q.sql_time_limit_ms || 2000,
      points: q.points,
      test_cases: q.test_cases.length
        ? q.test_cases.map((tc) => ({
            input_args_str: safeStringify(tc.input_args, "{}"),
            expected_output_str:
              (q.execution_mode || "function") === "function"
                ? safeStringify(tc.expected_output, "null")
                : String(tc.expected_output ?? ""),
            input_data: tc.input_data || "",
            sql_seed: tc.sql_seed || [],
            sql_expected: tc.sql_expected || { columns: [], rows: [] },
            weight: tc.weight || 1,
            is_hidden: tc.is_hidden,
          }))
        : EMPTY_QUESTION.test_cases,
    });
  };

  const handleDeleteQuestion = async (qid) => {
    setError("");
    try {
      const token = await getIdToken();
      await api.teacherDeleteQuestion(token, assessmentId, qid);
      await loadAssessment();
    } catch (err) {
      setError(err.message || "Could not delete question.");
    }
  };

  const handleMoveQuestion = async (index, direction) => {
    if (!assessment) return;
    const targetIdx = index + direction;
    if (targetIdx < 0 || targetIdx >= assessment.questions.length) return;
    const ids = assessment.questions.map((q) => q.id);
    const [moved] = ids.splice(index, 1);
    ids.splice(targetIdx, 0, moved);

    try {
      const token = await getIdToken();
      await api.teacherReorderQuestions(token, assessmentId, ids);
      await loadAssessment();
    } catch (err) {
      setError(err.message || "Could not reorder questions.");
    }
  };

  const handleExtractPdf = async (e) => {
    e.preventDefault();
    setError("");
    setInfoMsg("");
    setPdfWarnings([]);
    if (!pdfFile) {
      setError("Please select a .pdf file first.");
      return;
    }

    setExtracting(true);
    try {
      const token = await getIdToken();
      const res = await api.teacherExtractPdf(token, pdfFile);
      setPdfDrafts(res.extracted_questions || []);
      setPdfWarnings(res.warnings || []);
      setInfoMsg(
        `Extracted ${res.extracted_questions.length} draft question(s) from ${res.page_count} page(s). Review before saving.`
      );
    } catch (err) {
      setError(err.message || "PDF extraction failed.");
    } finally {
      setExtracting(false);
    }
  };

  const handleSaveDraftToAssessment = async (draft, index) => {
    setError("");
    if (draft.language === "needs_selection") {
      setError(`Please select Python or SQL for "${draft.title}" before saving.`);
      return;
    }
    try {
      const token = await getIdToken();
      await api.teacherAddQuestion(token, assessmentId, draft);
      setPdfDrafts((prev) => prev.filter((_, i) => i !== index));
      setInfoMsg(`Added "${draft.title}" to assessment.`);
      await loadAssessment();
    } catch (err) {
      setError(err.message || "Failed to save extracted question.");
    }
  };

  const handlePublish = async () => {
    setError("");
    try {
      const token = await getIdToken();
      const res = await api.teacherPublishAssessment(token, assessmentId);
      setInfoMsg(`Assessment published! 8-digit code: ${res.access_code}`);
      await loadAssessment();
    } catch (err) {
      setError(err.message || "Publish failed.");
    }
  };

  if (loading) return <div className="loading-screen">Loading assessment builder...</div>;

  return (
    <div className="page-shell">
      <Navbar
        name={profile?.name || firebaseUser?.email || "Teacher"}
        role="teacher"
        onLogout={async () => {
          await logout();
          navigate("/teacher/login", { replace: true });
        }}
        navLinks={[{ to: "/teacher/dashboard", label: "Teacher Dashboard" }]}
      />

      <div className="page-container">
        {error && <div className="violation-toast">{error}</div>}
        {infoMsg && (
          <div className="stat-box" style={{ borderColor: "#14b8a6", marginBottom: "16px" }}>
            {infoMsg}
          </div>
        )}

        {assessment && (
          <div className="card-panel">
            <div className="row-actions" style={{ justifyContent: "space-between" }}>
              <div>
                <h2 style={{ margin: "0 0 4px 0" }}>{assessment.title}</h2>
                <span className="auth-subtitle">
                  {assessment.questions.length} Questions • {assessment.total_marks} Total Marks •{" "}
                  {assessment.duration_minutes} mins
                </span>
              </div>
              <div className="row-actions">
                {assessment.access_code && (
                  <span className="code-pill">{assessment.access_code}</span>
                )}
                <button type="button" className="btn-teal" onClick={handlePublish}>
                  {assessment.is_published ? "Published (Active)" : "Publish & Generate Code"}
                </button>
                <button
                  type="button"
                  className="btn-secondary"
                  onClick={() => navigate(`/teacher/assessments/${assessmentId}/analytics`)}
                >
                  Analytics
                </button>
              </div>
            </div>
          </div>
        )}

        <div className="card-panel">
          <div className="row-actions" style={{ marginBottom: "18px" }}>
            <button
              type="button"
              className={mode === "manual" ? "btn-teal" : "btn-secondary"}
              onClick={() => setMode("manual")}
            >
              Option A: Type Question
            </button>
            <button
              type="button"
              className={mode === "pdf" ? "btn-teal" : "btn-secondary"}
              onClick={() => setMode("pdf")}
            >
              Option B: Upload PDF Question Paper
            </button>
          </div>

          {mode === "manual" ? (
            <form onSubmit={handleSaveQuestion}>
              <h3>{editingId ? "Edit Question" : "Add New Coding Question"}</h3>

              <div className="grid-4" style={{ marginBottom: "12px" }}>
                <div className="form-group">
                  <label>Question Title</label>
                  <input
                    type="text"
                    value={qForm.title}
                    onChange={(e) => setQForm({ ...qForm, title: e.target.value })}
                    placeholder="e.g. Employees Salary > 50000"
                  />
                </div>
                <div className="form-group">
                  <label>Language</label>
                  <select
                    className="form-select"
                    value={qForm.language}
                    onChange={(e) =>
                      setQForm({
                        ...qForm,
                        language: e.target.value,
                        starter_code: "",
                      })
                    }
                  >
                    <option value="python">Python</option>
                    <option value="sql">SQL</option>
                  </select>
                </div>
                <div className="form-group">
                  <label>Difficulty</label>
                  <select
                    className="form-select"
                    value={qForm.difficulty}
                    onChange={(e) => setQForm({ ...qForm, difficulty: e.target.value })}
                  >
                    <option value="Easy">Easy</option>
                    <option value="Medium">Medium</option>
                    <option value="Hard">Hard</option>
                  </select>
                </div>
                {qForm.language === "python" ? (
                  <div className="form-group">
                    <label>Execution Mode</label>
                    <select
                      className="form-select"
                      value={qForm.execution_mode}
                      onChange={(e) => setQForm({ ...qForm, execution_mode: e.target.value })}
                    >
                      <option value="function">Function-Based (LeetCode)</option>
                      <option value="stdio">Standard I/O (stdin/stdout)</option>
                    </select>
                  </div>
                ) : (
                  <div className="form-group">
                    <label>SQL Execution Mode</label>
                    <select
                      className="form-select"
                      value={qForm.sql_execution_mode}
                      onChange={(e) => setQForm({ ...qForm, sql_execution_mode: e.target.value })}
                    >
                      <option value="read_only_query">Read-Only Query</option>
                      <option value="stateful_database_task">Stateful Database Task</option>
                    </select>
                  </div>
                )}
              </div>

              {qForm.language === "python" && qForm.execution_mode === "function" && (
                <div className="stat-box" style={{ marginBottom: "16px", borderColor: "#14b8a6" }}>
                  <h4 style={{ marginTop: 0 }}>Python Function Signature</h4>
                  <div className="grid-2">
                    <div className="form-group">
                      <label>Function Name</label>
                      <input
                        type="text"
                        value={qForm.function_name}
                        onChange={(e) => setQForm({ ...qForm, function_name: e.target.value })}
                      />
                    </div>
                    <div className="form-group">
                      <label>Return Type</label>
                      <input
                        type="text"
                        value={qForm.return_type}
                        onChange={(e) => setQForm({ ...qForm, return_type: e.target.value })}
                      />
                    </div>
                  </div>
                  {qForm.function_params.map((p, pIdx) => (
                    <div key={pIdx} className="row-actions" style={{ marginBottom: "8px" }}>
                      <input
                        type="text"
                        style={{ maxWidth: "200px" }}
                        value={p.name}
                        placeholder="param name"
                        onChange={(e) => {
                          const next = [...qForm.function_params];
                          next[pIdx] = { ...next[pIdx], name: e.target.value };
                          setQForm({ ...qForm, function_params: next });
                        }}
                      />
                      <input
                        type="text"
                        style={{ maxWidth: "200px" }}
                        value={p.type}
                        placeholder="type"
                        onChange={(e) => {
                          const next = [...qForm.function_params];
                          next[pIdx] = { ...next[pIdx], type: e.target.value };
                          setQForm({ ...qForm, function_params: next });
                        }}
                      />
                      {qForm.function_params.length > 1 && (
                        <button
                          type="button"
                          className="btn-danger-outline"
                          onClick={() =>
                            setQForm({
                              ...qForm,
                              function_params: qForm.function_params.filter((_, i) => i !== pIdx),
                            })
                          }
                        >
                          Remove
                        </button>
                      )}
                    </div>
                  ))}
                  <button
                    type="button"
                    className="btn-secondary"
                    style={{ marginBottom: "10px" }}
                    onClick={() =>
                      setQForm({
                        ...qForm,
                        function_params: [...qForm.function_params, { name: "", type: "Any" }],
                      })
                    }
                  >
                    + Add Parameter
                  </button>
                  <div className="form-group" style={{ marginBottom: 0 }}>
                    <label>Starter Code (optional)</label>
                    <textarea
                      className="form-textarea"
                      style={{ fontFamily: "Consolas, monospace" }}
                      value={qForm.starter_code}
                      onChange={(e) => setQForm({ ...qForm, starter_code: e.target.value })}
                    />
                  </div>
                </div>
              )}

              {qForm.language === "sql" && qForm.sql_execution_mode === "stateful_database_task" && (
                <div className="stat-box" style={{ marginBottom: "16px", borderColor: "#14b8a6" }}>
                  <div className="row-actions" style={{ justifyContent: "space-between", marginBottom: "10px" }}>
                    <div>
                      <h4 style={{ margin: 0 }}>Stateful SQL Database Task (Empty Initial DB)</h4>
                      <span className="auth-subtitle">
                        Students start with an empty database and write their own CREATE TABLE, INSERT, UPDATE, ALTER, DELETE, and SELECT statements.
                      </span>
                    </div>
                  </div>

                  {qForm.sql_validation_rules.map((rule, rIdx) => (
                    <div key={rIdx} className="card-panel" style={{ padding: "12px", marginBottom: "10px" }}>
                      <div className="grid-4" style={{ marginBottom: "8px" }}>
                        <div className="form-group" style={{ marginBottom: 0 }}>
                          <label>Rule Type</label>
                          <select
                            className="form-select"
                            value={rule.type}
                            onChange={(e) => {
                              const next = [...qForm.sql_validation_rules];
                              next[rIdx] = { ...rule, type: e.target.value };
                              setQForm({ ...qForm, sql_validation_rules: next });
                            }}
                          >
                            <option value="table_exists">Table Exists</option>
                            <option value="column_exists">Column Exists</option>
                            <option value="row_count">Row Count</option>
                            <option value="query_check">Query Check</option>
                          </select>
                        </div>
                        <div className="form-group" style={{ marginBottom: 0 }}>
                          <label>Label</label>
                          <input
                            type="text"
                            value={rule.label}
                            onChange={(e) => {
                              const next = [...qForm.sql_validation_rules];
                              next[rIdx] = { ...rule, label: e.target.value };
                              setQForm({ ...qForm, sql_validation_rules: next });
                            }}
                          />
                        </div>
                        <div className="form-group" style={{ marginBottom: 0 }}>
                          <label>Points</label>
                          <input
                            type="number"
                            min={0.5}
                            step={0.5}
                            value={rule.points}
                            onChange={(e) => {
                              const next = [...qForm.sql_validation_rules];
                              next[rIdx] = { ...rule, points: Number(e.target.value) || 1 };
                              setQForm({ ...qForm, sql_validation_rules: next });
                            }}
                          />
                        </div>
                        <div className="form-group" style={{ marginBottom: 0, display: "flex", alignItems: "center", gap: "8px", paddingTop: "22px" }}>
                          <input
                            type="checkbox"
                            style={{ width: "auto" }}
                            checked={Boolean(rule.is_hidden)}
                            onChange={(e) => {
                              const next = [...qForm.sql_validation_rules];
                              next[rIdx] = { ...rule, is_hidden: e.target.checked };
                              setQForm({ ...qForm, sql_validation_rules: next });
                            }}
                          />
                          <span>Hidden</span>
                        </div>
                      </div>

                      {rule.type !== "query_check" ? (
                        <div className="grid-2">
                          <div className="form-group" style={{ marginBottom: 0 }}>
                            <label>Table Name</label>
                            <input
                              type="text"
                              value={rule.table_name}
                              onChange={(e) => {
                                const next = [...qForm.sql_validation_rules];
                                next[rIdx] = { ...rule, table_name: e.target.value };
                                setQForm({ ...qForm, sql_validation_rules: next });
                              }}
                            />
                          </div>
                          {rule.type === "column_exists" && (
                            <div className="form-group" style={{ marginBottom: 0 }}>
                              <label>Column Name</label>
                              <input
                                type="text"
                                value={rule.column_name}
                                onChange={(e) => {
                                  const next = [...qForm.sql_validation_rules];
                                  next[rIdx] = { ...rule, column_name: e.target.value };
                                  setQForm({ ...qForm, sql_validation_rules: next });
                                }}
                              />
                            </div>
                          )}
                          {rule.type === "row_count" && (
                            <div className="form-group" style={{ marginBottom: 0 }}>
                              <label>Expected Row Count</label>
                              <input
                                type="number"
                                value={rule.expected_count}
                                onChange={(e) => {
                                  const next = [...qForm.sql_validation_rules];
                                  next[rIdx] = { ...rule, expected_count: Number(e.target.value) || 0 };
                                  setQForm({ ...qForm, sql_validation_rules: next });
                                }}
                              />
                            </div>
                          )}
                        </div>
                      ) : (
                        <div className="form-group" style={{ marginBottom: 0 }}>
                          <label>Verification SELECT Query</label>
                          <input
                            type="text"
                            value={rule.query}
                            onChange={(e) => {
                              const next = [...qForm.sql_validation_rules];
                              next[rIdx] = { ...rule, query: e.target.value };
                              setQForm({ ...qForm, sql_validation_rules: next });
                            }}
                            placeholder="SELECT mark FROM students WHERE student_id = 102"
                          />
                        </div>
                      )}
                    </div>
                  ))}

                  <button
                    type="button"
                    className="btn-secondary"
                    style={{ marginBottom: "10px" }}
                    onClick={() =>
                      setQForm({
                        ...qForm,
                        sql_validation_rules: [
                          ...qForm.sql_validation_rules,
                          {
                            type: "table_exists",
                            label: "Validation check",
                            table_name: "students",
                            column_name: "",
                            expected_count: 0,
                            query: "",
                            expected: null,
                            require_order: false,
                            points: 1,
                            is_hidden: true,
                          },
                        ],
                      })
                    }
                  >
                    + Add Validation Rule
                  </button>

                  <div className="form-group" style={{ marginBottom: 0 }}>
                    <label>Starter SQL Comment (optional)</label>
                    <textarea
                      className="form-textarea"
                      style={{ fontFamily: "Consolas, monospace" }}
                      value={qForm.starter_code}
                      onChange={(e) => setQForm({ ...qForm, starter_code: e.target.value })}
                      placeholder="-- Write your SQL statements below"
                    />
                  </div>
                </div>
              )}

              {qForm.language === "sql" && qForm.sql_execution_mode === "read_only_query" && (
                <div className="stat-box" style={{ marginBottom: "16px", borderColor: "#14b8a6" }}>
                  <div className="row-actions" style={{ justifyContent: "space-between", marginBottom: "10px" }}>
                    <h4 style={{ margin: 0 }}>Database Tables &amp; Sample Records</h4>
                    <button
                      type="button"
                      className="btn-secondary"
                      onClick={() =>
                        setQForm({
                          ...qForm,
                          sql_schema: [
                            ...qForm.sql_schema,
                            {
                              table_name: `table_${qForm.sql_schema.length + 1}`,
                              columns: [{ name: "id", type: "INTEGER" }],
                              sample_rows: [[1]],
                            },
                          ],
                        })
                      }
                    >
                      + Add Table
                    </button>
                  </div>

                  {qForm.sql_schema.map((tbl, tIdx) => (
                    <div key={tIdx} className="card-panel" style={{ padding: "14px", marginBottom: "12px" }}>
                      <div className="row-actions" style={{ justifyContent: "space-between", marginBottom: "10px" }}>
                        <input
                          type="text"
                          style={{ maxWidth: "240px" }}
                          value={tbl.table_name}
                          placeholder="Table name"
                          onChange={(e) => {
                            const next = [...qForm.sql_schema];
                            next[tIdx] = { ...next[tIdx], table_name: e.target.value };
                            setQForm({ ...qForm, sql_schema: next });
                          }}
                        />
                        <div className="row-actions">
                          <button
                            type="button"
                            className="btn-secondary"
                            onClick={() => {
                              const next = [...qForm.sql_schema];
                              const cols = [...tbl.columns, { name: `col_${tbl.columns.length + 1}`, type: "TEXT" }];
                              const rows = tbl.sample_rows.map((r) => [...r, ""]);
                              next[tIdx] = { ...tbl, columns: cols, sample_rows: rows };
                              setQForm({ ...qForm, sql_schema: next });
                            }}
                          >
                            + Add Column
                          </button>
                          <button
                            type="button"
                            className="btn-secondary"
                            onClick={() => {
                              const next = [...qForm.sql_schema];
                              next[tIdx] = {
                                ...tbl,
                                sample_rows: [...tbl.sample_rows, tbl.columns.map(() => "")],
                              };
                              setQForm({ ...qForm, sql_schema: next });
                            }}
                          >
                            + Add Row
                          </button>
                          {qForm.sql_schema.length > 1 && (
                            <button
                              type="button"
                              className="btn-danger-outline"
                              onClick={() =>
                                setQForm({
                                  ...qForm,
                                  sql_schema: qForm.sql_schema.filter((_, i) => i !== tIdx),
                                })
                              }
                            >
                              Delete Table
                            </button>
                          )}
                        </div>
                      </div>

                      <div className="row-actions" style={{ marginBottom: "10px", gap: "8px" }}>
                        {tbl.columns.map((col, cIdx) => (
                          <div key={cIdx} className="row-actions" style={{ gap: "4px" }}>
                            <input
                              type="text"
                              style={{ width: "110px", padding: "5px 8px" }}
                              value={col.name}
                              onChange={(e) => {
                                const next = [...qForm.sql_schema];
                                const cols = [...tbl.columns];
                                cols[cIdx] = { ...cols[cIdx], name: e.target.value };
                                next[tIdx] = { ...tbl, columns: cols };
                                setQForm({ ...qForm, sql_schema: next });
                              }}
                            />
                            <select
                              className="form-select"
                              style={{ width: "105px", padding: "5px" }}
                              value={col.type}
                              onChange={(e) => {
                                const next = [...qForm.sql_schema];
                                const cols = [...tbl.columns];
                                cols[cIdx] = { ...cols[cIdx], type: e.target.value };
                                next[tIdx] = { ...tbl, columns: cols };
                                setQForm({ ...qForm, sql_schema: next });
                              }}
                            >
                              <option value="INTEGER">INTEGER</option>
                              <option value="TEXT">TEXT</option>
                              <option value="REAL">REAL</option>
                              <option value="BOOLEAN">BOOLEAN</option>
                              <option value="DATE">DATE</option>
                            </select>
                          </div>
                        ))}
                      </div>

                      <div style={{ overflowX: "auto" }}>
                        <table className="sql-grid-table">
                          <thead>
                            <tr>
                              {tbl.columns.map((c, ci) => (
                                <th key={ci}>{c.name}</th>
                              ))}
                              <th>Action</th>
                            </tr>
                          </thead>
                          <tbody>
                            {tbl.sample_rows.map((row, rIdx) => (
                              <tr key={rIdx}>
                                {tbl.columns.map((_, cIdx) => (
                                  <td key={cIdx}>
                                    <input
                                      type="text"
                                      style={{ width: "100%", padding: "4px 6px" }}
                                      value={row[cIdx] === null ? "NULL" : String(row[cIdx] ?? "")}
                                      onChange={(e) => {
                                        const next = [...qForm.sql_schema];
                                        const rows = tbl.sample_rows.map((r) => [...r]);
                                        rows[rIdx][cIdx] = parseCellInput(e.target.value);
                                        next[tIdx] = { ...tbl, sample_rows: rows };
                                        setQForm({ ...qForm, sql_schema: next });
                                      }}
                                    />
                                  </td>
                                ))}
                                <td>
                                  <button
                                    type="button"
                                    className="btn-danger-outline"
                                    onClick={() => {
                                      const next = [...qForm.sql_schema];
                                      next[tIdx] = {
                                        ...tbl,
                                        sample_rows: tbl.sample_rows.filter((_, i) => i !== rIdx),
                                      };
                                      setQForm({ ...qForm, sql_schema: next });
                                    }}
                                  >
                                    ×
                                  </button>
                                </td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    </div>
                  ))}

                  <div className="row-actions" style={{ justifyContent: "space-between", marginBottom: "10px" }}>
                    <label style={{ display: "flex", alignItems: "center", gap: "8px", fontSize: "13px" }}>
                      <input
                        type="checkbox"
                        checked={qForm.sql_require_order}
                        onChange={(e) => setQForm({ ...qForm, sql_require_order: e.target.checked })}
                      />
                      Require Exact Row Order (e.g. ORDER BY)
                    </label>
                  </div>

                  <div className="form-group" style={{ marginBottom: 0 }}>
                    <label>Starter SQL Query</label>
                    <textarea
                      className="form-textarea"
                      style={{ fontFamily: "Consolas, monospace" }}
                      value={qForm.starter_code}
                      onChange={(e) => setQForm({ ...qForm, starter_code: e.target.value })}
                      placeholder="SELECT name, salary FROM employees WHERE salary > 50000;"
                    />
                  </div>
                </div>
              )}

              <div className="grid-2">
                <div className="form-group">
                  <label>Short Description</label>
                  <input
                    type="text"
                    value={qForm.description}
                    onChange={(e) => setQForm({ ...qForm, description: e.target.value })}
                  />
                </div>
                <div className="form-group">
                  <label>Points</label>
                  <input
                    type="number"
                    min={1}
                    max={1000}
                    value={qForm.points}
                    onChange={(e) => setQForm({ ...qForm, points: e.target.value })}
                  />
                </div>
              </div>

              <div className="form-group">
                <label>Problem Statement</label>
                <textarea
                  className="form-textarea"
                  value={qForm.problem_statement}
                  onChange={(e) => setQForm({ ...qForm, problem_statement: e.target.value })}
                />
              </div>

              <div className="form-group">
                <label>Constraints</label>
                <textarea
                  className="form-textarea"
                  value={qForm.constraints}
                  onChange={(e) => setQForm({ ...qForm, constraints: e.target.value })}
                />
              </div>

              {!(qForm.language === "sql" && qForm.sql_execution_mode === "stateful_database_task") && (
                <>
                  <h4>Test Cases (Public for Run, Public + Hidden for Submit)</h4>
                  {qForm.test_cases.map((tc, idx) => (
                <div key={idx} className="stat-box" style={{ marginBottom: "10px" }}>
                  {qForm.language === "sql" ? (
                    <div>
                      <div className="form-group" style={{ marginBottom: "8px" }}>
                        <label>Expected Output Columns (comma-separated)</label>
                        <input
                          type="text"
                          value={(tc.sql_expected?.columns || []).join(", ")}
                          onChange={(e) => {
                            const cols = e.target.value.split(",").map((s) => s.trim()).filter(Boolean);
                            const next = [...qForm.test_cases];
                            const oldRows = tc.sql_expected?.rows || [];
                            const normRows = oldRows.map((r) => cols.map((_, i) => r[i] ?? ""));
                            next[idx] = { ...tc, sql_expected: { columns: cols, rows: normRows } };
                            setQForm({ ...qForm, test_cases: next });
                          }}
                          placeholder="name, salary"
                        />
                      </div>
                      <div style={{ overflowX: "auto", marginBottom: "8px" }}>
                        <table className="sql-grid-table">
                          <thead>
                            <tr>
                              {(tc.sql_expected?.columns || []).map((c, ci) => (
                                <th key={ci}>{c}</th>
                              ))}
                              <th>Action</th>
                            </tr>
                          </thead>
                          <tbody>
                            {(tc.sql_expected?.rows || []).map((row, rIdx) => (
                              <tr key={rIdx}>
                                {(tc.sql_expected?.columns || []).map((_, cIdx) => (
                                  <td key={cIdx}>
                                    <input
                                      type="text"
                                      style={{ width: "100%", padding: "4px 6px" }}
                                      value={row[cIdx] === null ? "NULL" : String(row[cIdx] ?? "")}
                                      onChange={(e) => {
                                        const next = [...qForm.test_cases];
                                        const rows = (tc.sql_expected?.rows || []).map((r) => [...r]);
                                        rows[rIdx][cIdx] = parseCellInput(e.target.value);
                                        next[idx] = {
                                          ...tc,
                                          sql_expected: { ...tc.sql_expected, rows },
                                        };
                                        setQForm({ ...qForm, test_cases: next });
                                      }}
                                    />
                                  </td>
                                ))}
                                <td>
                                  <button
                                    type="button"
                                    className="btn-danger-outline"
                                    onClick={() => {
                                      const next = [...qForm.test_cases];
                                      next[idx] = {
                                        ...tc,
                                        sql_expected: {
                                          ...tc.sql_expected,
                                          rows: (tc.sql_expected?.rows || []).filter((_, i) => i !== rIdx),
                                        },
                                      };
                                      setQForm({ ...qForm, test_cases: next });
                                    }}
                                  >
                                    ×
                                  </button>
                                </td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                      <button
                        type="button"
                        className="btn-secondary"
                        style={{ marginBottom: "8px" }}
                        onClick={() => {
                          const next = [...qForm.test_cases];
                          const cols = tc.sql_expected?.columns || [];
                          next[idx] = {
                            ...tc,
                            sql_expected: {
                              columns: cols,
                              rows: [...(tc.sql_expected?.rows || []), cols.map(() => "")],
                            },
                          };
                          setQForm({ ...qForm, test_cases: next });
                        }}
                      >
                        + Add Expected Row
                      </button>
                    </div>
                  ) : (
                    <div className="grid-2">
                      {qForm.execution_mode === "function" ? (
                        <div className="form-group" style={{ marginBottom: "8px" }}>
                          <label>Test Case #{idx + 1} Input Arguments (JSON)</label>
                          <textarea
                            className="form-textarea"
                            style={{ fontFamily: "Consolas, monospace" }}
                            value={tc.input_args_str}
                            onChange={(e) => {
                              const next = [...qForm.test_cases];
                              next[idx] = { ...next[idx], input_args_str: e.target.value };
                              setQForm({ ...qForm, test_cases: next });
                            }}
                          />
                        </div>
                      ) : (
                        <div className="form-group" style={{ marginBottom: "8px" }}>
                          <label>Test Case #{idx + 1} Stdin</label>
                          <textarea
                            className="form-textarea"
                            value={tc.input_data}
                            onChange={(e) => {
                              const next = [...qForm.test_cases];
                              next[idx] = { ...next[idx], input_data: e.target.value };
                              setQForm({ ...qForm, test_cases: next });
                            }}
                          />
                        </div>
                      )}
                      <div className="form-group" style={{ marginBottom: "8px" }}>
                        <label>
                          {qForm.execution_mode === "function"
                            ? "Expected Return Value (JSON)"
                            : "Expected Stdout"}
                        </label>
                        <textarea
                          className="form-textarea"
                          style={{ fontFamily: "Consolas, monospace" }}
                          value={tc.expected_output_str}
                          onChange={(e) => {
                            const next = [...qForm.test_cases];
                            next[idx] = { ...next[idx], expected_output_str: e.target.value };
                            setQForm({ ...qForm, test_cases: next });
                          }}
                        />
                      </div>
                    </div>
                  )}

                  <div className="row-actions" style={{ justifyContent: "space-between" }}>
                    <div className="row-actions" style={{ gap: "16px" }}>
                      <label style={{ display: "flex", alignItems: "center", gap: "6px", fontSize: "13px" }}>
                        <input
                          type="checkbox"
                          checked={tc.is_hidden}
                          onChange={(e) => {
                            const next = [...qForm.test_cases];
                            next[idx] = { ...next[idx], is_hidden: e.target.checked };
                            setQForm({ ...qForm, test_cases: next });
                          }}
                        />
                        Hidden test case
                      </label>
                      <label style={{ display: "flex", alignItems: "center", gap: "6px", fontSize: "13px" }}>
                        Weight:
                        <input
                          type="number"
                          min={0.1}
                          step={0.5}
                          style={{ width: "70px", padding: "4px 6px" }}
                          value={tc.weight}
                          onChange={(e) => {
                            const next = [...qForm.test_cases];
                            next[idx] = { ...next[idx], weight: e.target.value };
                            setQForm({ ...qForm, test_cases: next });
                          }}
                        />
                      </label>
                    </div>
                    {qForm.test_cases.length > 1 && (
                      <button
                        type="button"
                        className="btn-danger-outline"
                        onClick={() =>
                          setQForm({
                            ...qForm,
                            test_cases: qForm.test_cases.filter((_, i) => i !== idx),
                          })
                        }
                      >
                        Remove
                      </button>
                    )}
                  </div>
                </div>
              ))}
                </>
              )}

              <div className="row-actions" style={{ marginTop: "12px" }}>
                {!(qForm.language === "sql" && qForm.sql_execution_mode === "stateful_database_task") && (
                  <button
                    type="button"
                    className="btn-secondary"
                    onClick={() =>
                      setQForm({
                        ...qForm,
                        test_cases: [
                          ...qForm.test_cases,
                          {
                            input_args_str: "{}",
                            expected_output_str: "null",
                            input_data: "",
                            sql_seed: [],
                            sql_expected: { columns: ["name", "salary"], rows: [] },
                            weight: 1,
                            is_hidden: true,
                          },
                        ],
                      })
                    }
                  >
                    + Add Test Case
                  </button>
                )}
                <button type="submit" className="btn-teal" disabled={savingQ}>
                  {savingQ ? "Saving..." : editingId ? "Update Question" : "Save Question"}
                </button>
                {editingId && (
                  <button
                    type="button"
                    className="btn-secondary"
                    onClick={() => {
                      setEditingId(null);
                      setQForm(EMPTY_QUESTION);
                    }}
                  >
                    Cancel Edit
                  </button>
                )}
              </div>
            </form>
          ) : (
            <PdfDraftReviewSection
              pdfDrafts={pdfDrafts}
              pdfWarnings={pdfWarnings}
              extracting={extracting}
              onSelectFile={setPdfFile}
              onExtractPdf={handleExtractPdf}
              onUpdateDraft={(idx, patch) => {
                setPdfDrafts((prev) =>
                  prev.map((item, i) => (i === idx ? { ...item, ...patch } : item))
                );
              }}
              onPreviewDraft={(draft, idx) =>
                setPreviewQuestion({ ...draft, index: idx, public_test_cases: [] })
              }
              onEditInBuilder={(draft, idx) => {
                setQForm({
                  ...EMPTY_QUESTION,
                  ...draft,
                  language: draft.language === "needs_selection" ? "python" : draft.language,
                  sql_validation_rules:
                    draft.sql_validation_rules?.length > 0
                      ? draft.sql_validation_rules
                      : EMPTY_QUESTION.sql_validation_rules,
                  test_cases:
                    draft.test_cases?.length > 0
                      ? draft.test_cases
                      : EMPTY_QUESTION.test_cases,
                });
                setPdfDrafts((prev) => prev.filter((_, i) => i !== idx));
                setMode("manual");
              }}
              onApproveDraft={handleSaveDraftToAssessment}
              onDiscardDraft={(idx) =>
                setPdfDrafts((prev) => prev.filter((_, i) => i !== idx))
              }
            />
          )}
        </div>

        {assessment && (
          <div className="card-panel">
            <h3>Assessment Questions ({assessment.questions.length})</h3>
            {assessment.questions.length === 0 ? (
              <p className="auth-subtitle">No questions added yet.</p>
            ) : (
              assessment.questions.map((q, idx) => (
                <div key={q.id} className="stat-box" style={{ marginBottom: "10px" }}>
                  <div className="row-actions" style={{ justifyContent: "space-between" }}>
                    <div>
                      <strong>
                        Q{idx + 1}. {q.title}
                      </strong>{" "}
                      <span className="badge badge-blue">{q.difficulty || "Medium"}</span>{" "}
                      <span className="badge badge-teal">{q.points} pts</span>{" "}
                      <span className="badge badge-blue">
                        {q.language === "sql"
                          ? q.sql_execution_mode === "stateful_database_task"
                            ? "SQL (Stateful DB)"
                            : "SQL"
                          : q.execution_mode === "function"
                            ? `def ${q.function_name}(...)`
                            : "stdio"}
                      </span>{" "}
                      <span className="badge badge-amber">{q.test_cases.length} test cases</span>
                    </div>
                    <div className="row-actions">
                      <button
                        type="button"
                        className="btn-secondary"
                        onClick={() =>
                          setPreviewQuestion({
                            ...q,
                            index: idx,
                            public_test_cases: (q.test_cases || [])
                              .filter((tc) => !tc.is_hidden)
                              .map((tc, i) => ({
                                index: i,
                                input_args: tc.input_args,
                                expected_output: tc.expected_output,
                                input_data: tc.input_data,
                                sql_seed: tc.sql_seed,
                                sql_expected: tc.sql_expected,
                              })),
                          })
                        }
                      >
                        Preview as Student
                      </button>
                      <button
                        type="button"
                        className="btn-secondary"
                        disabled={idx === 0}
                        onClick={() => handleMoveQuestion(idx, -1)}
                      >
                        ↑
                      </button>
                      <button
                        type="button"
                        className="btn-secondary"
                        disabled={idx === assessment.questions.length - 1}
                        onClick={() => handleMoveQuestion(idx, 1)}
                      >
                        ↓
                      </button>
                      <button
                        type="button"
                        className="btn-secondary"
                        onClick={() => handleEditQuestion(q)}
                      >
                        Edit
                      </button>
                      <button
                        type="button"
                        className="btn-danger-outline"
                        onClick={() => handleDeleteQuestion(q.id)}
                      >
                        Delete
                      </button>
                    </div>
                  </div>
                </div>
              ))
            )}
          </div>
        )}

        {previewQuestion && (
          <div className="card-panel" style={{ borderColor: "#14b8a6" }}>
            <div className="row-actions" style={{ justifyContent: "space-between", marginBottom: "10px" }}>
              <h3 style={{ margin: 0 }}>Student View Preview</h3>
              <button
                type="button"
                className="btn-secondary"
                onClick={() => setPreviewQuestion(null)}
              >
                Close Preview
              </button>
            </div>
            <div className="lc-left-pane" style={{ maxHeight: "520px" }}>
              <QuestionDescriptionPanel
                question={previewQuestion}
                index={previewQuestion.index || 0}
              />
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
