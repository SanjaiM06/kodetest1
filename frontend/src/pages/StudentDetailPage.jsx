import { useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import Navbar from "../components/Navbar";
import { useAuth } from "../context/AuthContext";
import { api } from "../services/api";

export default function StudentDetailPage() {
  const { assessmentId, participantId } = useParams();
  const navigate = useNavigate();
  const { profile, firebaseUser, getIdToken, logout } = useAuth();

  const [detail, setDetail] = useState(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    async function load() {
      try {
        const token = await getIdToken();
        if (!token) return;
        const res = await api.teacherGetStudentDetail(token, assessmentId, participantId);
        setDetail(res);
      } catch (err) {
        setError(err.message || "Failed to load student details.");
      } finally {
        setLoading(false);
      }
    }
    load();
  }, [assessmentId, participantId, getIdToken]);

  return (
    <div className="page-shell">
      <Navbar
        name={profile?.name || firebaseUser?.email || "Teacher"}
        role="teacher"
        onLogout={async () => {
          await logout();
          navigate("/teacher/login", { replace: true });
        }}
        navLinks={[
          { to: `/teacher/assessments/${assessmentId}/analytics`, label: "Back to Analytics" },
        ]}
      />

      <div className="page-container">
        {loading ? (
          <p className="auth-subtitle">Loading student details...</p>
        ) : error ? (
          <div className="violation-toast">{error}</div>
        ) : (
          <>
            <div className="card-panel">
              <h2>{detail.student_name}</h2>
              <p className="auth-subtitle">
                Email: {detail.student_email} • Student ID: {detail.student_id}
                {detail.roll_number ? ` • Roll No: ${detail.roll_number}` : ""}
              </p>
              <div className="grid-4">
                <div className="stat-box">
                  <div className="stat-label">Score</div>
                  <div className="stat-value">
                    {detail.total_score} / {detail.max_score}
                  </div>
                </div>
                <div className="stat-box">
                  <div className="stat-label">Status</div>
                  <div className="stat-value" style={{ fontSize: "18px" }}>
                    {detail.status}
                  </div>
                </div>
                <div className="stat-box">
                  <div className="stat-label">Time Spent</div>
                  <div className="stat-value">{detail.time_spent_seconds}s</div>
                </div>
                <div className="stat-box">
                  <div className="stat-label">Violations</div>
                  <div className="stat-value">{detail.violation_count}</div>
                </div>
              </div>
              <p style={{ fontSize: "13px", color: "var(--text-muted)", marginTop: "12px" }}>
                Started: {detail.started_at ? new Date(detail.started_at).toLocaleString() : "—"} •
                Submitted:{" "}
                {detail.submitted_at ? new Date(detail.submitted_at).toLocaleString() : "—"}
              </p>
            </div>

            <div className="card-panel">
              <h3>Question-wise Submissions</h3>
              {detail.questions.map((q, idx) => (
                <div key={q.question_id} className="stat-box" style={{ marginBottom: "14px" }}>
                  <div className="row-actions" style={{ justifyContent: "space-between", marginBottom: "8px" }}>
                    <strong>
                      Q{idx + 1}. {q.question_title}
                    </strong>
                    <div className="row-actions">
                      <span className="badge badge-teal">
                        Score: {q.score} / {q.max_score}
                      </span>
                      <span className="badge badge-blue">
                        Test Cases: {q.passed_test_cases} / {q.total_test_cases}
                      </span>
                    </div>
                  </div>

                  <pre
                    style={{
                      background: "#090a0d",
                      padding: "12px",
                      borderRadius: "6px",
                      overflowX: "auto",
                      fontSize: "13px",
                    }}
                  >
                    {q.source_code || "# No code submitted"}
                  </pre>

                  {q.last_stderr && (
                    <pre className="output-error" style={{ marginTop: "8px" }}>
                      {q.last_stderr}
                    </pre>
                  )}
                </div>
              ))}
            </div>

            <div className="card-panel">
              <h3>Recorded Anti-Cheating Violations ({detail.violations.length})</h3>
              {detail.violations.length === 0 ? (
                <p className="auth-subtitle">No violations recorded.</p>
              ) : (
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>Type</th>
                      <th>Details</th>
                      <th>Timestamp</th>
                    </tr>
                  </thead>
                  <tbody>
                    {detail.violations.map((v) => (
                      <tr key={v.id}>
                        <td>
                          <span className="badge badge-red">{v.violation_type}</span>
                        </td>
                        <td>{v.details}</td>
                        <td>{new Date(v.occurred_at).toLocaleString()}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}
            </div>
          </>
        )}
      </div>
    </div>
  );
}
