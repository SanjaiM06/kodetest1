export default function PdfDraftReviewSection({
  pdfDrafts,
  pdfWarnings,
  extracting,
  onSelectFile,
  onExtractPdf,
  onUpdateDraft,
  onPreviewDraft,
  onEditInBuilder,
  onApproveDraft,
  onDiscardDraft,
}) {
  return (
    <div>
      <h3>Upload Text-Based PDF Question Paper</h3>
      <p className="auth-subtitle">
        Supports Python and SQL questions. Extracted questions are shown as drafts so you can review and edit them before saving.
      </p>
      <form onSubmit={onExtractPdf} className="row-actions" style={{ marginBottom: "16px" }}>
        <input
          type="file"
          accept="application/pdf,.pdf"
          onChange={(e) => onSelectFile(e.target.files?.[0] || null)}
        />
        <button type="submit" className="btn-teal" disabled={extracting}>
          {extracting ? "Extracting..." : "Extract Questions"}
        </button>
      </form>

      {pdfWarnings.map((w, i) => (
        <div key={i} className="violation-toast">
          {w}
        </div>
      ))}

      {pdfDrafts.map((draft, idx) => (
        <div key={idx} className="stat-box" style={{ marginBottom: "14px" }}>
          <div className="grid-4">
            <div className="form-group">
              <label>Draft Title</label>
              <input
                type="text"
                value={draft.title}
                onChange={(e) => onUpdateDraft(idx, { title: e.target.value })}
              />
            </div>
            <div className="form-group">
              <label>Language</label>
              <select
                className="form-select"
                value={draft.language || "needs_selection"}
                onChange={(e) => onUpdateDraft(idx, { language: e.target.value })}
              >
                <option value="needs_selection">Needs language selection</option>
                <option value="python">Python</option>
                <option value="sql">SQL</option>
              </select>
            </div>
            <div className="form-group">
              <label>Difficulty</label>
              <select
                className="form-select"
                value={draft.difficulty || "Medium"}
                onChange={(e) => onUpdateDraft(idx, { difficulty: e.target.value })}
              >
                <option value="Easy">Easy</option>
                <option value="Medium">Medium</option>
                <option value="Hard">Hard</option>
              </select>
            </div>
            <div className="form-group">
              <label>Points</label>
              <input
                type="number"
                value={draft.points}
                onChange={(e) => onUpdateDraft(idx, { points: Number(e.target.value) || 10 })}
              />
            </div>
          </div>

          {draft.structured_content?.tables?.length > 0 && (
            <div style={{ marginBottom: "10px" }}>
              <span className="badge badge-teal">
                {draft.structured_content.tables.length} Table(s) Reconstructed
              </span>{" "}
              <span className="badge badge-blue">
                {draft.structured_content.parts?.length || 0} Part(s) Detected
              </span>
            </div>
          )}

          <div className="form-group">
            <label>Problem Statement</label>
            <textarea
              className="form-textarea"
              value={draft.problem_statement}
              onChange={(e) => onUpdateDraft(idx, { problem_statement: e.target.value })}
            />
          </div>

          {draft.language === "sql" && draft.sql_validation_rules?.length > 0 && (
            <div style={{ marginBottom: "10px" }}>
              <span className="badge badge-teal">
                {draft.sql_validation_rules.length} Auto-Generated Validation Rule(s) (
                {draft.sql_validation_rules.reduce((acc, r) => acc + (Number(r.points) || 0), 0)} pts)
              </span>
              <ul style={{ margin: "6px 0 0 18px", fontSize: "13px", color: "var(--text-muted)" }}>
                {draft.sql_validation_rules.slice(0, 6).map((r, rIdx) => (
                  <li key={rIdx}>
                    {r.label} — <strong>{r.points} pts</strong> ({r.is_hidden ? "Hidden" : "Public"})
                  </li>
                ))}
                {draft.sql_validation_rules.length > 6 && (
                  <li>...and {draft.sql_validation_rules.length - 6} more rule(s)</li>
                )}
              </ul>
            </div>
          )}

          {draft.language === "python" && draft.test_cases?.length > 0 && (
            <div style={{ marginBottom: "10px" }}>
              <span className="badge badge-teal">
                {draft.test_cases.length} Extracted Test Case(s)
              </span>
            </div>
          )}

          <div className="row-actions">
            <button
              type="button"
              className="btn-secondary"
              onClick={() => onPreviewDraft(draft, idx)}
            >
              Preview as Student
            </button>
            <button
              type="button"
              className="btn-secondary"
              onClick={() => onEditInBuilder(draft, idx)}
            >
              Edit Rules / Test Cases
            </button>
            <button
              type="button"
              className="btn-teal"
              onClick={() => onApproveDraft(draft, idx)}
            >
              Approve &amp; Add Question
            </button>
            <button
              type="button"
              className="btn-danger-outline"
              onClick={() => onDiscardDraft(idx)}
            >
              Discard
            </button>
          </div>
        </div>
      ))}
    </div>
  );
}
