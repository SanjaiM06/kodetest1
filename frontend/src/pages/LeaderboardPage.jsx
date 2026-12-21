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

export default function LeaderboardPage() {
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
        const res = await api.getLeaderboard(token, assessmentId);
        setData(res);
      } catch (err) {
        setError(err.message || "Failed to load leaderboard.");
      } finally {
        setLoading(false);
      }
    }
    load();
  }, [assessmentId, getIdToken]);

  const homePath =
    profile?.role === "teacher" ? "/teacher/dashboard" : "/student/dashboard";

  return (
    <div className="page-shell">
      <Navbar
        name={profile?.name || firebaseUser?.email || "User"}
        role={profile?.role}
        onLogout={async () => {
          await logout();
          navigate("/login", { replace: true });
        }}
        navLinks={[{ to: homePath, label: "Dashboard" }]}
      />

      <div className="page-container">
        <div className="card-panel">
          <div className="row-actions" style={{ justifyContent: "space-between", marginBottom: "12px" }}>
            <h2 style={{ margin: 0 }}>
              Leaderboard {data ? `— ${data.title}` : ""}
            </h2>
            <button type="button" className="btn-secondary" onClick={() => navigate(homePath)}>
              Back to Dashboard
            </button>
          </div>

          {loading ? (
            <p className="auth-subtitle">Loading rankings...</p>
          ) : error ? (
            <div className="violation-toast">{error}</div>
          ) : data.entries.length === 0 ? (
            <p className="auth-subtitle">No completed submissions yet.</p>
          ) : (
            <table className="data-table">
              <thead>
                <tr>
                  <th>Rank</th>
                  <th>Student Name</th>
                  <th>Total Score</th>
                  <th>Completion Time</th>
                </tr>
              </thead>
              <tbody>
                {data.entries.map((entry) => (
                  <tr key={`${entry.rank}-${entry.student_name}`}>
                    <td>
                      <span className={`badge ${entry.rank <= 3 ? "badge-teal" : "badge-blue"}`}>
                        #{entry.rank}
                      </span>
                    </td>
                    <td>{entry.student_name}</td>
                    <td>
                      {entry.total_score} / {entry.max_score}
                    </td>
                    <td>{formatDuration(entry.time_spent_seconds)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      </div>
    </div>
  );
}
