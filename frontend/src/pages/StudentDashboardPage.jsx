import { useCallback, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import Navbar from "../components/Navbar";
import { useAuth } from "../context/AuthContext";
import { api } from "../services/api";

function formatDuration(seconds) {
  const m = Math.floor(seconds / 60);
  const s = seconds % 60;
  return `${m}m ${s}s`;
}

export default function StudentDashboardPage() {
  const navigate = useNavigate();
  const { profile, firebaseUser, getIdToken, logout } = useAuth();

  const [code, setCode] = useState("");
  const [joining, setJoining] = useState(false);
  const [joinError, setJoinError] = useState("");
  const [joinedAssessment, setJoinedAssessment] = useState(null);
  const [starting, setStarting] = useState(false);

  const [attempts, setAttempts] = useState([]);
  const [loadingAttempts, setLoadingAttempts] = useState(true);

  const loadAttempts = useCallback(async () => {
    try {
      const token = await getIdToken();
      if (!token) return;
      const data = await api.studentGetAttempts(token);
      setAttempts(data);
    } catch (err) {
      console.error("Failed to load attempts:", err);
    } finally {
      setLoadingAttempts(false);
    }
  }, [getIdToken]);

  useEffect(() => {
    loadAttempts();
  }, [loadAttempts]);

  const handleJoin = async (e) => {
    e.preventDefault();
    setJoinError("");
    const cleaned = code.trim();
    if (!/^\d{8}$/.test(cleaned)) {
      setJoinError("Please enter a valid 8-digit numeric assessment code.");
      return;
    }

    setJoining(true);
    try {
      const token = await getIdToken();
      const data = await api.studentJoinAssessment(token, cleaned);
      setJoinedAssessment(data);
      loadAttempts();
    } catch (err) {
      setJoinError(err.message || "Could not join assessment.");
    } finally {
      setJoining(false);
    }
  };

  const handleStartAssessment = async () => {
    if (!joinedAssessment) return;
    setStarting(true);
    setJoinError("");
    try {
      const token = await getIdToken();
      await api.studentStartAssessment(token, joinedAssessment.assessment_id);
      navigate(`/student/assessments/${joinedAssessment.assessment_id}`);
    } catch (err) {
      setJoinError(err.message || "Could not start assessment.");
      setStarting(false);
    }
  };

  const handleLogout = async () => {
    await logout();
    navigate("/login", { replace: true });
  };

  const displayName = profile?.name || firebaseUser?.email || "Student";

  return (
    <div className="page-shell">
      <Navbar
        name={displayName}
        role="student"
        onLogout={handleLogout}
        navLinks={[{ to: "/dashboard", label: "Python Sandbox" }]}
      />

      <div className="page-container">
        <div className="card-panel">
          <h2>Join Coding Assessment</h2>
          <p className="auth-subtitle" style={{ marginBottom: "16px" }}>
            Enter the 8-digit numeric access code provided by your teacher.
          </p>

          {joinError && (
            <div className="violation-toast" role="alert">
              {joinError}
            </div>
          )}

          <form onSubmit={handleJoin} className="row-actions" style={{ gap: "12px" }}>
            <input
              type="text"
              maxLength={8}
              value={code}
              onChange={(e) => setCode(e.target.value.replace(/\D/g, ""))}
              placeholder="8-digit code (e.g. 48291034)"
              style={{
                maxWidth: "280px",
                padding: "11px 14px",
                background: "var(--bg-panel-alt)",
                border: "1px solid var(--border-color)",
                borderRadius: "var(--radius)",
                color: "var(--text-main)",
                fontSize: "16px",
                letterSpacing: "2px",
                fontFamily: "Consolas, monospace",
              }}
            />
            <button type="submit" className="btn-teal" style={{ width: "auto" }} disabled={joining}>
              {joining ? "Verifying..." : "Verify & Join"}
            </button>
          </form>

          {joinedAssessment && (
            <div
              className="stat-box"
              style={{ marginTop: "20px", borderColor: "#14b8a6", textAlign: "left" }}
            >
              <h3 style={{ margin: "0 0 8px 0" }}>{joinedAssessment.title}</h3>
              {joinedAssessment.description && (
                <p style={{ color: "var(--text-muted)", margin: "0 0 10px 0" }}>
                  {joinedAssessment.description}
                </p>
              )}
              {joinedAssessment.instructions && (
                <p style={{ fontSize: "13px", margin: "0 0 12px 0" }}>
                  <strong>Instructions:</strong> {joinedAssessment.instructions}
                </p>
              )}
              <div className="row-actions" style={{ gap: "16px", marginBottom: "14px" }}>
                <span className="badge badge-blue">
                  Questions: {joinedAssessment.question_count}
                </span>
                <span className="badge badge-teal">
                  Total Marks: {joinedAssessment.total_marks}
                </span>
                <span className="badge badge-amber">
                  Duration: {joinedAssessment.duration_minutes} mins
                </span>
                <span className="badge badge-red">
                  Violation Limit: {joinedAssessment.violation_limit}
                </span>
              </div>
              <button
                type="button"
                className="btn-teal"
                onClick={handleStartAssessment}
                disabled={starting}
              >
                {starting
                  ? "Entering..."
                  : joinedAssessment.status === "in_progress"
                    ? "Resume Assessment"
                    : "Start Assessment"}
              </button>
            </div>
          )}
        </div>

        <div className="card-panel">
          <h2>My Assessment Attempts</h2>
          {loadingAttempts ? (
            <p className="auth-subtitle">Loading attempts...</p>
          ) : attempts.length === 0 ? (
            <p className="auth-subtitle">You have not joined any assessments yet.</p>
          ) : (
            <div style={{ overflowX: "auto" }}>
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Assessment</th>
                    <th>Code</th>
                    <th>Status</th>
                    <th>Score</th>
                    <th>Time Spent</th>
                    <th>Violations</th>
                    <th>Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {attempts.map((a) => (
                    <tr key={a.participant_id}>
                      <td>{a.title}</td>
                      <td>
                        {a.access_code ? <span className="code-pill">{a.access_code}</span> : "—"}
                      </td>
                      <td>
                        <span
                          className={`badge ${
                            a.status === "submitted"
                              ? "badge-teal"
                              : a.status === "in_progress"
                                ? "badge-amber"
                                : a.status === "terminated_violation"
                                  ? "badge-red"
                                  : "badge-blue"
                          }`}
                        >
                          {a.status}
                        </span>
                      </td>
                      <td>
                        {a.show_results_immediately || a.status !== "in_progress"
                          ? `${a.total_score} / ${a.max_score}`
                          : "Pending"}
                      </td>
                      <td>{formatDuration(a.time_spent_seconds)}</td>
                      <td>{a.violation_count}</td>
                      <td className="row-actions">
                        {(a.status === "joined" || a.status === "in_progress") && (
                          <button
                            type="button"
                            className="btn-secondary"
                            onClick={() => navigate(`/student/assessments/${a.assessment_id}`)}
                          >
                            Continue
                          </button>
                        )}
                        <button
                          type="button"
                          className="btn-secondary"
                          onClick={() => navigate(`/assessments/${a.assessment_id}/leaderboard`)}
                        >
                          Leaderboard
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
