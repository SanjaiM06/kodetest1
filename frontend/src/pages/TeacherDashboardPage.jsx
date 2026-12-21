import { useCallback, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import Navbar from "../components/Navbar";
import { useAuth } from "../context/AuthContext";
import { api } from "../services/api";

export default function TeacherDashboardPage() {
  const navigate = useNavigate();
  const { profile, firebaseUser, getIdToken, logout } = useAuth();

  const [assessments, setAssessments] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [copiedCode, setCopiedCode] = useState("");

  // Create form state
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [instructions, setInstructions] = useState(
    "Write clean Python 3 code. Do not exit fullscreen or switch tabs."
  );
  const [durationMinutes, setDurationMinutes] = useState(60);
  const [violationLimit, setViolationLimit] = useState(3);
  const [violationAction, setViolationAction] = useState("terminate");
  const [sequentialNav, setSequentialNav] = useState(false);
  const [showResults, setShowResults] = useState(true);
  const [creating, setCreating] = useState(false);

  const loadAssessments = useCallback(async () => {
    try {
      const token = await getIdToken();
      if (!token) return;
      const list = await api.teacherListAssessments(token);
      setAssessments(list);
    } catch (err) {
      setError(err.message || "Failed to load assessments.");
    } finally {
      setLoading(false);
    }
  }, [getIdToken]);

  useEffect(() => {
    loadAssessments();
  }, [loadAssessments]);

  const handleCreate = async (e) => {
    e.preventDefault();
    setError("");
    if (!title.trim()) {
      setError("Assessment title is required.");
      return;
    }
    setCreating(true);
    try {
      const token = await getIdToken();
      const created = await api.teacherCreateAssessment(token, {
        title: title.trim(),
        description: description.trim(),
        instructions: instructions.trim(),
        duration_minutes: Number(durationMinutes) || 60,
        violation_limit: Number(violationLimit) || 3,
        violation_action: violationAction,
        sequential_navigation: sequentialNav,
        show_results_immediately: showResults,
      });
      navigate(`/teacher/assessments/${created.id}/edit`);
    } catch (err) {
      setError(err.message || "Could not create assessment.");
      setCreating(false);
    }
  };

  const handlePublish = async (assessmentId) => {
    setError("");
    try {
      const token = await getIdToken();
      await api.teacherPublishAssessment(token, assessmentId);
      loadAssessments();
    } catch (err) {
      setError(err.message || "Could not publish assessment.");
    }
  };

  const handleToggleActive = async (a) => {
    setError("");
    try {
      const token = await getIdToken();
      if (a.is_active) {
        await api.teacherCloseAssessment(token, a.id);
      } else {
        await api.teacherReopenAssessment(token, a.id);
      }
      loadAssessments();
    } catch (err) {
      setError(err.message || "Could not update assessment status.");
    }
  };

  const copyCode = async (code) => {
    try {
      await navigator.clipboard.writeText(code);
      setCopiedCode(code);
      setTimeout(() => setCopiedCode(""), 2000);
    } catch {
      setCopiedCode(code);
    }
  };

  return (
    <div className="page-shell">
      <Navbar
        name={profile?.name || firebaseUser?.email || "Teacher"}
        role="teacher"
        onLogout={async () => {
          await logout();
          navigate("/teacher/login", { replace: true });
        }}
      />

      <div className="page-container">
        {error && <div className="violation-toast">{error}</div>}

        <div className="card-panel">
          <h2>Create New Assessment</h2>
          <form onSubmit={handleCreate}>
            <div className="grid-2">
              <div className="form-group">
                <label htmlFor="aTitle">Assessment Title</label>
                <input
                  id="aTitle"
                  type="text"
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                  placeholder="e.g. Python Midterm Lab"
                />
              </div>
              <div className="form-group">
                <label htmlFor="aDuration">Duration (Minutes)</label>
                <input
                  id="aDuration"
                  type="number"
                  min={1}
                  max={600}
                  value={durationMinutes}
                  onChange={(e) => setDurationMinutes(e.target.value)}
                />
              </div>
            </div>

            <div className="grid-2">
              <div className="form-group">
                <label htmlFor="aDesc">Description</label>
                <textarea
                  id="aDesc"
                  className="form-textarea"
                  value={description}
                  onChange={(e) => setDescription(e.target.value)}
                  placeholder="Topics covered, grading notes..."
                />
              </div>
              <div className="form-group">
                <label htmlFor="aInst">Instructions for Students</label>
                <textarea
                  id="aInst"
                  className="form-textarea"
                  value={instructions}
                  onChange={(e) => setInstructions(e.target.value)}
                />
              </div>
            </div>

            <div className="grid-4" style={{ marginBottom: "16px" }}>
              <div className="form-group" style={{ marginBottom: 0 }}>
                <label htmlFor="vLimit">Violation Limit</label>
                <input
                  id="vLimit"
                  type="number"
                  min={1}
                  max={20}
                  value={violationLimit}
                  onChange={(e) => setViolationLimit(e.target.value)}
                />
              </div>
              <div className="form-group" style={{ marginBottom: 0 }}>
                <label htmlFor="vAction">Action at Limit</label>
                <select
                  id="vAction"
                  className="form-select"
                  value={violationAction}
                  onChange={(e) => setViolationAction(e.target.value)}
                >
                  <option value="terminate">Terminate Test</option>
                  <option value="cooldown">Terminate + 10m Cooldown</option>
                </select>
              </div>
              <div className="form-group" style={{ marginBottom: 0, display: "flex", alignItems: "center", gap: "8px", paddingTop: "22px" }}>
                <input
                  id="seqNav"
                  type="checkbox"
                  style={{ width: "auto" }}
                  checked={sequentialNav}
                  onChange={(e) => setSequentialNav(e.target.checked)}
                />
                <label htmlFor="seqNav" style={{ margin: 0 }}>Sequential Questions</label>
              </div>
              <div className="form-group" style={{ marginBottom: 0, display: "flex", alignItems: "center", gap: "8px", paddingTop: "22px" }}>
                <input
                  id="showRes"
                  type="checkbox"
                  style={{ width: "auto" }}
                  checked={showResults}
                  onChange={(e) => setShowResults(e.target.checked)}
                />
                <label htmlFor="showRes" style={{ margin: 0 }}>Show Marks Immediately</label>
              </div>
            </div>

            <button type="submit" className="btn-teal" style={{ width: "auto" }} disabled={creating}>
              {creating ? "Creating..." : "Create & Add Questions"}
            </button>
          </form>
        </div>

        <div className="card-panel">
          <h2>My Assessments</h2>
          {loading ? (
            <p className="auth-subtitle">Loading assessments...</p>
          ) : assessments.length === 0 ? (
            <p className="auth-subtitle">No assessments created yet.</p>
          ) : (
            <div style={{ overflowX: "auto" }}>
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Title</th>
                    <th>8-Digit Code</th>
                    <th>Questions / Marks</th>
                    <th>Participants</th>
                    <th>Status</th>
                    <th>Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {assessments.map((a) => (
                    <tr key={a.id}>
                      <td>{a.title}</td>
                      <td>
                        {a.access_code ? (
                          <div className="row-actions">
                            <span className="code-pill">{a.access_code}</span>
                            <button
                              type="button"
                              className="btn-secondary"
                              onClick={() => copyCode(a.access_code)}
                            >
                              {copiedCode === a.access_code ? "Copied!" : "Copy"}
                            </button>
                          </div>
                        ) : (
                          <span className="badge badge-amber">Draft</span>
                        )}
                      </td>
                      <td>
                        {a.question_count} Qs / {a.total_marks} pts
                      </td>
                      <td>{a.participant_count}</td>
                      <td>
                        {!a.is_published ? (
                          <span className="badge badge-amber">Unpublished</span>
                        ) : a.is_active ? (
                          <span className="badge badge-teal">Active</span>
                        ) : (
                          <span className="badge badge-red">Closed</span>
                        )}
                      </td>
                      <td className="row-actions">
                        <button
                          type="button"
                          className="btn-secondary"
                          onClick={() => navigate(`/teacher/assessments/${a.id}/edit`)}
                        >
                          Questions / PDF
                        </button>
                        <button
                          type="button"
                          className="btn-secondary"
                          onClick={() => navigate(`/teacher/assessments/${a.id}/analytics`)}
                        >
                          Analytics
                        </button>
                        {!a.is_published ? (
                          <button
                            type="button"
                            className="btn-teal"
                            style={{ padding: "7px 12px", fontSize: "12px" }}
                            onClick={() => handlePublish(a.id)}
                          >
                            Publish
                          </button>
                        ) : (
                          <button
                            type="button"
                            className="btn-danger-outline"
                            onClick={() => handleToggleActive(a)}
                          >
                            {a.is_active ? "Close" : "Reopen"}
                          </button>
                        )}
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
