const API_BASE = import.meta.env.VITE_API_BASE_URL || "/api";

async function request(path, { method = "GET", body = null, token = null, isFormData = false } = {}) {
  const headers = {};
  if (!isFormData) {
    headers["Content-Type"] = "application/json";
  }
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }

  const response = await fetch(`${API_BASE}${path}`, {
    method,
    headers,
    body: body ? (isFormData ? body : JSON.stringify(body)) : undefined,
  });

  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    const err = new Error(data.detail || data.error || `Request failed (${response.status})`);
    err.status = response.status;
    err.data = data;
    throw err;
  }

  return data;
}

export const api = {
  // Auth & Profile
  verifyToken: (idToken, name = "") =>
    request("/auth/verify-token", {
      method: "POST",
      body: { id_token: idToken, name },
    }),

  saveProfile: (idToken, name, mobile, rollNumber = "") =>
    request("/auth/profile", {
      method: "POST",
      body: { id_token: idToken, name, mobile, roll_number: rollNumber },
    }),

  registerTeacher: (idToken, { name, department = "", institution = "", inviteCode = "" }) =>
    request("/auth/teacher/register", {
      method: "POST",
      body: {
        id_token: idToken,
        name,
        department,
        institution,
        invite_code: inviteCode,
      },
    }),

  getMe: (token) => request("/auth/me", { token }),

  // Standalone Sandbox Session
  getSessionStatus: (token, resetActive = false) =>
    request(`/sessions/status?reset_active=${resetActive ? "true" : "false"}`, { token }),

  startSession: (token) =>
    request("/sessions/start", { method: "POST", token }),

  endSession: (token, sessionId = null, reason = null) =>
    request("/sessions/end", {
      method: "POST",
      token,
      body: { session_id: sessionId, reason },
    }),

  executeCode: (token, { code, stdin = "", sessionId = null }) =>
    request("/execute", {
      method: "POST",
      token,
      body: { code, stdin, session_id: sessionId },
    }),

  // Teacher Assessments
  teacherListAssessments: (token) =>
    request("/teacher/assessments", { token }),

  teacherCreateAssessment: (token, payload) =>
    request("/teacher/assessments", { method: "POST", token, body: payload }),

  teacherGetAssessment: (token, assessmentId) =>
    request(`/teacher/assessments/${assessmentId}`, { token }),

  teacherUpdateAssessment: (token, assessmentId, payload) =>
    request(`/teacher/assessments/${assessmentId}`, { method: "PATCH", token, body: payload }),

  teacherAddQuestion: (token, assessmentId, payload) =>
    request(`/teacher/assessments/${assessmentId}/questions`, { method: "POST", token, body: payload }),

  teacherUpdateQuestion: (token, assessmentId, questionId, payload) =>
    request(`/teacher/assessments/${assessmentId}/questions/${questionId}`, {
      method: "PATCH",
      token,
      body: payload,
    }),

  teacherDeleteQuestion: (token, assessmentId, questionId) =>
    request(`/teacher/assessments/${assessmentId}/questions/${questionId}`, {
      method: "DELETE",
      token,
    }),

  teacherReorderQuestions: (token, assessmentId, questionIds) =>
    request(`/teacher/assessments/${assessmentId}/questions/reorder`, {
      method: "POST",
      token,
      body: { question_ids: questionIds },
    }),

  teacherExtractPdf: (token, file) => {
    const formData = new FormData();
    formData.append("file", file);
    return request("/teacher/pdf/extract", {
      method: "POST",
      token,
      body: formData,
      isFormData: true,
    });
  },

  teacherPublishAssessment: (token, assessmentId) =>
    request(`/teacher/assessments/${assessmentId}/publish`, { method: "POST", token }),

  teacherCloseAssessment: (token, assessmentId) =>
    request(`/teacher/assessments/${assessmentId}/close`, { method: "POST", token }),

  teacherReopenAssessment: (token, assessmentId) =>
    request(`/teacher/assessments/${assessmentId}/reopen`, { method: "POST", token }),

  teacherGetAnalytics: (token, assessmentId) =>
    request(`/teacher/assessments/${assessmentId}/analytics`, { token }),

  teacherGetStudentDetail: (token, assessmentId, participantId) =>
    request(`/teacher/assessments/${assessmentId}/students/${participantId}`, { token }),

  // Student Assessments
  studentGetAttempts: (token) =>
    request("/student/assessments/attempts", { token }),

  studentJoinAssessment: (token, code) =>
    request("/student/assessments/join", { method: "POST", token, body: { code } }),

  studentStartAssessment: (token, assessmentId) =>
    request(`/student/assessments/${assessmentId}/start`, { method: "POST", token }),

  studentGetWorkspace: (token, assessmentId) =>
    request(`/student/assessments/${assessmentId}/workspace`, { token }),

  studentSaveAnswer: (token, assessmentId, questionId, sourceCode) =>
    request(`/student/assessments/${assessmentId}/questions/${questionId}/save`, {
      method: "POST",
      token,
      body: { source_code: sourceCode },
    }),

  studentRunCode: (token, assessmentId, questionId, sourceCode, stdin = "") =>
    request(`/student/assessments/${assessmentId}/questions/${questionId}/run`, {
      method: "POST",
      token,
      body: { source_code: sourceCode, stdin },
    }),

  studentSubmitQuestion: (token, assessmentId, questionId, sourceCode) =>
    request(`/student/assessments/${assessmentId}/questions/${questionId}/submit`, {
      method: "POST",
      token,
      body: { source_code: sourceCode },
    }),

  studentSubmitAssessment: (token, assessmentId) =>
    request(`/student/assessments/${assessmentId}/submit`, { method: "POST", token }),

  studentReportViolation: (token, assessmentId, violationType, details = "") =>
    request(`/student/assessments/${assessmentId}/violation`, {
      method: "POST",
      token,
      body: { violation_type: violationType, details },
    }),

  // Leaderboard
  getLeaderboard: (token, assessmentId) =>
    request(`/assessments/${assessmentId}/leaderboard`, { token }),
};
