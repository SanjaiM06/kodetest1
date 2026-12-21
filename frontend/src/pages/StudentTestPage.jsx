import { useCallback, useEffect, useRef, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import LeetCodeTestPanel from "../components/LeetCodeTestPanel";
import MonacoCodeEditor from "../components/MonacoCodeEditor";
import QuestionDescriptionPanel from "../components/QuestionDescriptionPanel";
import { useAuth } from "../context/AuthContext";
import { api } from "../services/api";

function formatTimer(seconds) {
  const m = String(Math.floor(seconds / 60)).padStart(2, "0");
  const s = String(seconds % 60).padStart(2, "0");
  return `${m}:${s}`;
}

export default function StudentTestPage() {
  const { assessmentId } = useParams();
  const navigate = useNavigate();
  const { getIdToken } = useAuth();

  const [workspace, setWorkspace] = useState(null);
  const [loading, setLoading] = useState(true);
  const [errorMsg, setErrorMsg] = useState("");
  const [currentIdx, setCurrentIdx] = useState(0);

  const [codeByQ, setCodeByQ] = useState({});
  const [subStateByQ, setSubStateByQ] = useState({});
  const [stdin, setStdin] = useState("");
  const [running, setRunning] = useState(false);
  const [submittingQ, setSubmittingQ] = useState(false);
  const [submittingAll, setSubmittingAll] = useState(false);

  const [execResult, setExecResult] = useState(null);
  const [execError, setExecError] = useState("");
  const [remainingSeconds, setRemainingSeconds] = useState(0);
  const [violationCount, setViolationCount] = useState(0);
  const [warningBanner, setWarningBanner] = useState("");

  // Resizable split-pane state
  const [leftWidthPct, setLeftWidthPct] = useState(44);
  const [editorHeightPct, setEditorHeightPct] = useState(60);
  const splitShellRef = useRef(null);
  const rightPaneRef = useRef(null);

  const isSubmittingRef = useRef(false);
  const saveTimerRef = useRef(null);
  const execSeqRef = useRef(0);

  const loadWorkspace = useCallback(async () => {
    try {
      const token = await getIdToken();
      if (!token) return;
      const data = await api.studentGetWorkspace(token, assessmentId);
      if (data.status === "joined") {
        await api.studentStartAssessment(token, assessmentId);
        data.status = "in_progress";
      }
      setWorkspace(data);
      setRemainingSeconds(data.remaining_seconds);
      setViolationCount(data.violation_count);

      const initialCode = {};
      for (const q of data.questions) {
        const saved = data.submissions[q.id]?.source_code;
        initialCode[q.id] =
          saved !== undefined && saved !== ""
            ? saved
            : q.language === "sql" || q.execution_mode === "function"
              ? q.starter_code || ""
              : "";
      }
      setCodeByQ(initialCode);
      setSubStateByQ(data.submissions || {});
    } catch (err) {
      setErrorMsg(err.message || "Failed to load assessment workspace.");
    } finally {
      setLoading(false);
    }
  }, [assessmentId, getIdToken]);

  useEffect(() => {
    loadWorkspace();
  }, [loadWorkspace]);

  const handleFinalSubmit = useCallback(
    async (autoReason = null) => {
      if (isSubmittingRef.current) return;
      isSubmittingRef.current = true;
      setSubmittingAll(true);
      try {
        const token = await getIdToken();
        if (token) {
          await api.studentSubmitAssessment(token, assessmentId);
        }
        if (document.fullscreenElement) {
          await document.exitFullscreen().catch(() => {});
        }
        if (autoReason) {
          setWarningBanner(autoReason);
        }
        navigate(`/assessments/${assessmentId}/leaderboard`, { replace: true });
      } catch (err) {
        if (err.status === 403) {
          navigate(`/assessments/${assessmentId}/leaderboard`, { replace: true });
          return;
        }
        setErrorMsg(err.message || "Failed to submit assessment.");
        isSubmittingRef.current = false;
        setSubmittingAll(false);
      }
    },
    [assessmentId, getIdToken, navigate]
  );

  useEffect(() => {
    if (!workspace || workspace.status !== "in_progress") return undefined;
    if (remainingSeconds <= 0) {
      handleFinalSubmit("Time expired. Assessment auto-submitted.");
      return undefined;
    }

    const timer = setInterval(() => {
      setRemainingSeconds((prev) => {
        if (prev <= 1) {
          clearInterval(timer);
          handleFinalSubmit("Time expired. Assessment auto-submitted.");
          return 0;
        }
        return prev - 1;
      });
    }, 1000);

    return () => clearInterval(timer);
  }, [workspace, remainingSeconds <= 0, handleFinalSubmit]);

  useEffect(() => {
    if (!workspace || workspace.status !== "in_progress") return undefined;

    const recordViolation = async (type, details) => {
      if (isSubmittingRef.current) return;
      try {
        const token = await getIdToken();
        if (!token) return;
        const res = await api.studentReportViolation(token, assessmentId, type, details);
        setViolationCount(res.violation_count);
        if (res.action_taken === "terminated" || res.action_taken === "cooldown") {
          isSubmittingRef.current = true;
          if (document.fullscreenElement) {
            await document.exitFullscreen().catch(() => {});
          }
          navigate("/student/dashboard", { replace: true });
        } else if (res.action_taken === "warning") {
          setWarningBanner(
            `Warning (${res.violation_count}/${res.violation_limit}): ${details}. Exceeding the limit will terminate your test.`
          );
        }
      } catch {
        // Ignore transient network errors
      }
    };

    const onVisibility = () => {
      if (document.visibilityState === "hidden") {
        recordViolation("tab_switch", "Switched tabs or minimized browser");
      }
    };
    const onBlur = () => recordViolation("window_blur", "Window lost focus");
    const onFullscreen = () => {
      if (!document.fullscreenElement && !document.webkitFullscreenElement) {
        recordViolation("fullscreen_exit", "Exited fullscreen mode");
      }
    };
    const preventCopyPaste = (e) => e.preventDefault();
    const onBeforeInput = (e) => {
      if (
        e.inputType === "insertFromPaste" ||
        e.inputType === "insertFromPasteAsQuotation" ||
        e.inputType === "insertFromDrop"
      ) {
        e.preventDefault();
      }
    };
    const onKeyDown = (e) => {
      const key = e.key.toLowerCase();
      if (
        e.key === "F12" ||
        (e.ctrlKey && e.shiftKey && (key === "i" || key === "j" || key === "c")) ||
        (e.ctrlKey && key === "u") ||
        (e.ctrlKey && key === "r") ||
        e.key === "F5"
      ) {
        e.preventDefault();
      }
    };

    document.addEventListener("visibilitychange", onVisibility);
    window.addEventListener("blur", onBlur);
    document.addEventListener("fullscreenchange", onFullscreen);
    document.addEventListener("webkitfullscreenchange", onFullscreen);
    document.addEventListener("copy", preventCopyPaste);
    document.addEventListener("cut", preventCopyPaste);
    document.addEventListener("paste", preventCopyPaste);
    document.addEventListener("contextmenu", preventCopyPaste);
    document.addEventListener("beforeinput", onBeforeInput);
    document.addEventListener("dragover", preventCopyPaste);
    document.addEventListener("drop", preventCopyPaste);
    document.addEventListener("keydown", onKeyDown);

    return () => {
      document.removeEventListener("visibilitychange", onVisibility);
      window.removeEventListener("blur", onBlur);
      document.removeEventListener("fullscreenchange", onFullscreen);
      document.removeEventListener("webkitfullscreenchange", onFullscreen);
      document.removeEventListener("copy", preventCopyPaste);
      document.removeEventListener("cut", preventCopyPaste);
      document.removeEventListener("paste", preventCopyPaste);
      document.removeEventListener("contextmenu", preventCopyPaste);
      document.removeEventListener("beforeinput", onBeforeInput);
      document.removeEventListener("dragover", preventCopyPaste);
      document.removeEventListener("drop", preventCopyPaste);
      document.removeEventListener("keydown", onKeyDown);
    };
  }, [workspace, assessmentId, getIdToken, navigate]);

  const startVerticalDrag = (e) => {
    e.preventDefault();
    const onMove = (moveEvent) => {
      if (!splitShellRef.current) return;
      const rect = splitShellRef.current.getBoundingClientRect();
      const pct = ((moveEvent.clientX - rect.left) / rect.width) * 100;
      setLeftWidthPct(Math.min(70, Math.max(25, pct)));
    };
    const onUp = () => {
      window.removeEventListener("mousemove", onMove);
      window.removeEventListener("mouseup", onUp);
    };
    window.addEventListener("mousemove", onMove);
    window.addEventListener("mouseup", onUp);
  };

  const startHorizontalDrag = (e) => {
    e.preventDefault();
    const onMove = (moveEvent) => {
      if (!rightPaneRef.current) return;
      const rect = rightPaneRef.current.getBoundingClientRect();
      const pct = ((moveEvent.clientY - rect.top) / rect.height) * 100;
      setEditorHeightPct(Math.min(78, Math.max(35, pct)));
    };
    const onUp = () => {
      window.removeEventListener("mousemove", onMove);
      window.removeEventListener("mouseup", onUp);
    };
    window.addEventListener("mousemove", onMove);
    window.addEventListener("mouseup", onUp);
  };

  const currentQuestion = workspace?.questions?.[currentIdx] || null;
  const currentCode = currentQuestion ? codeByQ[currentQuestion.id] ?? "" : "";
  const currentLang = currentQuestion?.language || "python";
  const currentMode = currentQuestion?.execution_mode || "function";

  const saveCodeNow = async (questionId, codeText) => {
    try {
      const token = await getIdToken();
      if (!token) return;
      const saved = await api.studentSaveAnswer(token, assessmentId, questionId, codeText);
      setSubStateByQ((prev) => ({ ...prev, [questionId]: saved }));
    } catch {
      // Non-fatal auto-save
    }
  };

  const handleCodeChange = (nextCode) => {
    if (!currentQuestion) return;
    const qid = currentQuestion.id;
    setCodeByQ((prev) => ({ ...prev, [qid]: nextCode }));

    if (saveTimerRef.current) clearTimeout(saveTimerRef.current);
    saveTimerRef.current = setTimeout(() => {
      saveCodeNow(qid, nextCode);
    }, 900);
  };

  const switchQuestion = async (nextIdx) => {
    if (!workspace || nextIdx < 0 || nextIdx >= workspace.questions.length) return;
    if (workspace.sequential_navigation && nextIdx > currentIdx + 1) return;
    if (currentQuestion) {
      await saveCodeNow(currentQuestion.id, codeByQ[currentQuestion.id] ?? "");
    }
    execSeqRef.current += 1;
    setCurrentIdx(nextIdx);
    setExecResult(null);
    setExecError("");
  };

  const handleRun = async () => {
    if (!currentQuestion || running || submittingQ) return;
    if (!currentCode.trim()) {
      setExecError(
        currentLang === "sql"
          ? "Please write some SQL statements first."
          : "Please write some Python code first."
      );
      return;
    }
    const seq = ++execSeqRef.current;
    setRunning(true);
    setExecError("");
    setExecResult(null);
    try {
      const token = await getIdToken();
      const res = await api.studentRunCode(
        token,
        assessmentId,
        currentQuestion.id,
        currentCode,
        currentLang === "python" && currentMode === "stdio" ? stdin : ""
      );
      if (seq !== execSeqRef.current) return;
      setExecResult(res);
    } catch (err) {
      if (seq !== execSeqRef.current) return;
      setExecError(err.message || "Code execution failed.");
    } finally {
      if (seq === execSeqRef.current) {
        setRunning(false);
      }
    }
  };

  const handleSubmitQuestion = async () => {
    if (!currentQuestion || submittingQ || running) return;
    if (!currentCode.trim()) {
      setExecError(
        currentLang === "sql"
          ? "Please write SQL statements before submitting."
          : "Please write Python code before submitting."
      );
      return;
    }
    const seq = ++execSeqRef.current;
    setSubmittingQ(true);
    setExecError("");
    setExecResult(null);
    try {
      const token = await getIdToken();
      const res = await api.studentSubmitQuestion(
        token,
        assessmentId,
        currentQuestion.id,
        currentCode
      );
      if (seq !== execSeqRef.current) return;
      setSubStateByQ((prev) => ({
        ...prev,
        [currentQuestion.id]: {
          ...(prev[currentQuestion.id] || {}),
          question_id: currentQuestion.id,
          source_code: currentCode,
          status: res.status,
          passed_test_cases: res.passed_test_cases,
          total_test_cases: res.total_test_cases,
          score: res.score,
          max_score: res.max_score,
          last_stderr: res.last_stderr,
        },
      }));

      if (!workspace.show_results_immediately) {
        setExecResult({
          execution_mode: currentLang === "sql" ? "sql" : currentMode,
          status_description: "Answer submitted and recorded.",
          public_results: [],
          hidden_passed: 0,
          hidden_total: 0,
          global_error: "",
          error_line: null,
          is_error: false,
        });
      } else if (currentLang === "sql" && currentQuestion.sql_execution_mode === "stateful_database_task") {
        setExecResult({
          execution_mode: "sql_stateful",
          status_label: res.status_label || "",
          status_description:
            res.status_label ||
            (res.total_test_cases > 0 &&
            res.passed_test_cases === res.total_test_cases &&
            !res.global_error
              ? `Accepted – ${res.score}/${res.max_score} points`
              : `Submitted: ${res.passed_test_cases}/${res.total_test_cases} Checks Passed (${res.score}/${res.max_score} points)`),
          validation_results: res.validation_results || [],
          query_results: res.query_results || [],
          statement_messages: res.statement_messages || [],
          stateful_tables: res.stateful_tables || [],
          hidden_passed: res.hidden_passed || 0,
          hidden_total: res.hidden_total || 0,
          global_error: res.global_error || "",
          error_line: res.error_line || null,
          is_error:
            Boolean(res.global_error) ||
            res.status === "error" ||
            res.total_test_cases === 0 ||
            res.passed_test_cases < res.total_test_cases,
        });
      } else if (currentLang === "sql" || currentMode === "function") {
        setExecResult({
          execution_mode: currentLang === "sql" ? "sql" : "function",
          status_label: res.status_label || "",
          status_description:
            res.status_label ||
            (res.total_test_cases > 0 &&
            res.passed_test_cases === res.total_test_cases &&
            !res.global_error
              ? `Accepted (${res.score}/${res.max_score} pts)`
              : res.total_test_cases === 0
                ? `Wrong Answer (0/${res.max_score} pts)`
                : `Submitted: ${res.passed_test_cases}/${res.total_test_cases} Passed (${res.score}/${res.max_score} pts)`),
          public_results: res.public_results || [],
          hidden_passed: res.hidden_passed || 0,
          hidden_total: res.hidden_total || 0,
          global_error: res.global_error || "",
          error_line: res.error_line || null,
          is_error:
            Boolean(res.global_error) ||
            res.total_test_cases === 0 ||
            res.passed_test_cases < res.total_test_cases,
        });
      } else {
        setExecResult({
          execution_mode: "stdio",
          status_label: res.status_label || "",
          status_description:
            res.status_label ||
            `Evaluated: ${res.passed_test_cases}/${res.total_test_cases} Test Cases Passed (${res.score}/${res.max_score} pts)`,
          stdout: "",
          stderr: res.last_stderr || "",
          compile_output: "",
          error_line: res.error_line || null,
          is_error:
            Boolean(res.last_stderr) ||
            res.score < res.max_score ||
            res.passed_test_cases < res.total_test_cases,
        });
      }
    } catch (err) {
      if (seq !== execSeqRef.current) return;
      setExecError(err.message || "Submission failed.");
    } finally {
      if (seq === execSeqRef.current) {
        setSubmittingQ(false);
      }
    }
  };

  if (loading) return <div className="loading-screen">Loading assessment workspace...</div>;
  if (errorMsg) {
    return (
      <div className="page-container">
        <div className="violation-toast">{errorMsg}</div>
        <button type="button" className="btn-secondary" onClick={() => navigate("/student/dashboard")}>
          Back to Student Dashboard
        </button>
      </div>
    );
  }
  if (!workspace) return null;

  const activeErrorLine =
    execResult?.error_line ||
    execResult?.public_results?.find((r) => r.error_line)?.error_line ||
    null;

  return (
    <div className="page-shell">
      <div className="test-topbar">
        <div className="row-actions" style={{ gap: "12px" }}>
          <div className="logo" style={{ fontSize: "18px", fontWeight: 700 }}>
            Kode<span style={{ color: "#14b8a6" }}>Test</span>
          </div>
          <strong style={{ fontSize: "14px" }}>{workspace.title}</strong>
        </div>

        <div className="row-actions" style={{ gap: "8px" }}>
          <button
            type="button"
            className="compiler-btn btn-run-code"
            disabled={running || submittingQ}
            onClick={handleRun}
          >
            {running ? "Running..." : "▶ Run"}
          </button>
          <button
            type="button"
            className="btn-teal"
            style={{ padding: "8px 16px", fontSize: "13.5px" }}
            disabled={submittingQ || running}
            onClick={handleSubmitQuestion}
          >
            {submittingQ ? "Submitting..." : "Submit"}
          </button>
        </div>

        <div className="row-actions" style={{ gap: "10px" }}>
          <button
            type="button"
            className="btn-secondary"
            onClick={() => document.documentElement.requestFullscreen?.().catch(() => {})}
          >
            Fullscreen
          </button>
          <span className="badge badge-amber">Time: {formatTimer(remainingSeconds)}</span>
          <span className="badge badge-red">
            Violations: {violationCount}/{workspace.violation_limit}
          </span>
          <button
            type="button"
            className="btn-secondary"
            disabled={submittingAll}
            onClick={() => handleFinalSubmit(null)}
          >
            {submittingAll ? "Finishing..." : "Finish Test"}
          </button>
        </div>
      </div>

      {warningBanner && (
        <div className="violation-toast" style={{ margin: "8px 12px 0 12px" }}>
          {warningBanner}
        </div>
      )}

      <div className="test-question-nav">
        {workspace.questions.map((q, idx) => {
          const st = subStateByQ[q.id]?.status || "unanswered";
          const isCurrent = idx === currentIdx;
          const disabled = workspace.sequential_navigation && idx > currentIdx + 1;
          return (
            <button
              key={q.id}
              type="button"
              disabled={disabled}
              className={`q-nav-btn ${isCurrent ? "current" : ""} ${
                st === "evaluated" ? "evaluated" : st === "saved" ? "saved" : ""
              }`}
              onClick={() => switchQuestion(idx)}
            >
              Q{idx + 1} {st === "evaluated" ? "✓" : ""}
            </button>
          );
        })}

        <div style={{ marginLeft: "auto" }} className="row-actions">
          <button
            type="button"
            className="btn-secondary"
            disabled={currentIdx === 0}
            onClick={() => switchQuestion(currentIdx - 1)}
          >
            Previous
          </button>
          <button
            type="button"
            className="btn-secondary"
            disabled={currentIdx >= workspace.questions.length - 1}
            onClick={() => switchQuestion(currentIdx + 1)}
          >
            Next
          </button>
        </div>
      </div>

      {currentQuestion && (
        <div className="lc-split-shell" ref={splitShellRef}>
          <div className="lc-left-pane" style={{ width: `${leftWidthPct}%` }}>
            <QuestionDescriptionPanel question={currentQuestion} index={currentIdx} />
          </div>

          <div
            className="lc-splitter-v"
            onMouseDown={startVerticalDrag}
            role="separator"
            aria-orientation="vertical"
          />

          <div className="lc-right-pane" ref={rightPaneRef}>
            <div
              style={{
                height: `${editorHeightPct}%`,
                minHeight: "220px",
                display: "flex",
                flexDirection: "column",
                overflow: "hidden",
              }}
            >
              <MonacoCodeEditor
                language={currentLang}
                code={currentCode}
                onChange={handleCodeChange}
                onRunShortcut={handleRun}
                canReset={
                  (currentLang === "sql" || currentMode === "function") &&
                  Boolean(currentQuestion.starter_code)
                }
                onResetStarter={() => handleCodeChange(currentQuestion.starter_code || "")}
                errorLine={activeErrorLine}
              />
            </div>

            <div
              className="lc-splitter-h"
              onMouseDown={startHorizontalDrag}
              role="separator"
              aria-orientation="horizontal"
            />

            <div
              style={{
                flex: 1,
                minHeight: "160px",
                display: "flex",
                flexDirection: "column",
                overflow: "hidden",
              }}
            >
              <LeetCodeTestPanel
                language={currentLang}
                executionMode={currentMode}
                sqlExecutionMode={currentQuestion.sql_execution_mode || "read_only_query"}
                publicTestCases={currentQuestion.public_test_cases || []}
                sqlSchema={currentQuestion.sql_schema || []}
                stdin={stdin}
                onStdinChange={setStdin}
                running={running || submittingQ}
                result={execResult}
                errorMessage={execError}
              />
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
