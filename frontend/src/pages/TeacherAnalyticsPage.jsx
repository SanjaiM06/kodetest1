import { useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import Navbar from "../components/Navbar";
import { useAuth } from "../context/AuthContext";
import { api } from "../services/api";

function formatDuration(seconds) {
  const m = Math.floor(seconds / 60);
  const s = seconds % 60;
  return `${m}m ${s}s`;
}

export default function TeacherAnalyticsPage() {
  const { assessmentId } = useParams();
  const navigate = useNavigate();
  const { profile, firebaseUser, getIdToken, logout } = useAuth();

  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    async function load() {
      try {
        const token = await getIdToken();
        if (!token) return;
        const res = await api.teacherGetAnalytics(token, assessmentId);
        setData(res);
      } catch (err) {
        setError(err.message || "Failed to load analytics.");
      } finally {
        setLoading(false);
      }
    }
    load();
  }, [assessmentId, getIdToken]);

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
        {loading ? (
          <p className="auth-subtitle">Loading analytics...</p>
        ) : error ? (
          <div className="violation-toast">{error}</div>
        ) : (
          <>
            <div className="card-panel">
              <div className="row-actions" style={{ justifyContent: "space-between", marginBottom: "16px" }}>
                <h2 style={{ margin: 0 }}>{data.title} — Overview</h2>
                {data.access_code && <span className="code-pill">{data.access_code}</span>}
              </div>

              <div className="grid-4">
                <div className="stat-box">
                  <div className="stat-label">Questions / Marks</div>
                  <div className="stat-value">
                    {data.total_questions} / {data.total_marks}
                  </div>
                </div>
                <div className="stat-box">
                  <div className="stat-label">Registered</div>
                  <div className="stat-value">{data.registered_count}</div>
                </div>
                <div className="stat-box">
                  <div className="stat-label">Completed</div>
                  <div className="stat-value">{data.completed_count}</div>
                </div>
                <div className="stat-box">
                  <div className="stat-label">Pending</div>
                  <div className="stat-value">{data.pending_count}</div>
                </div>
              </div>
            </div>

            <div className="card-panel">
              <h3>Leaderboard</h3>
              {data.leaderboard.length === 0 ? (
                <p className="auth-subtitle">No completed submissions yet.</p>
              ) : (
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>Rank</th>
                      <th>Student Name</th>
                      <th>Score</th>
                      <th>Completion Time</th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.leaderboard.map((row) => (
                      <tr key={`${row.rank}-${row.student_name}`}>
                        <td>#{row.rank}</td>
                        <td>{row.student_name}</td>
                        <td>
                          {row.total_score} / {row.max_score}
                        </td>
                        <td>{formatDuration(row.time_spent_seconds)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}
            </div>

            <div className="card-panel">
              <h3>All Participants</h3>
              {data.participants.length === 0 ? (
                <p className="auth-subtitle">No students have joined yet.</p>
              ) : (
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>Name</th>
                      <th>Email</th>
                      <th>Status</th>
                      <th>Score</th>
                      <th>Violations</th>
                      <th>Actions</th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.participants.map((p) => (
                      <tr key={p.participant_id}>
                        <td>{p.student_name}</td>
                        <td>{p.student_email}</td>
                        <td>
                          <span className="badge badge-blue">{p.status}</span>
                        </td>
                        <td>
                          {p.total_score} / {p.max_score}
                        </td>
                        <td>{p.violation_count}</td>
                        <td>
                          <button
                            type="button"
                            className="btn-secondary"
                            onClick={() =>
                              navigate(
                                `/teacher/assessments/${assessmentId}/students/${p.participant_id}`
                              )
                            }
                          >
                            View Details
                          </button>
                        </td>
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
