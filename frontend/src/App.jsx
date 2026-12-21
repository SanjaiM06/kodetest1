import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import ProtectedRoute from "./components/ProtectedRoute";
import { AuthProvider } from "./context/AuthContext";
import AssessmentBuilderPage from "./pages/AssessmentBuilderPage";
import DashboardPage from "./pages/DashboardPage";
import LeaderboardPage from "./pages/LeaderboardPage";
import LoginPage from "./pages/LoginPage";
import SignupPage from "./pages/SignupPage";
import StudentDashboardPage from "./pages/StudentDashboardPage";
import StudentDetailPage from "./pages/StudentDetailPage";
import StudentTestPage from "./pages/StudentTestPage";
import TeacherAnalyticsPage from "./pages/TeacherAnalyticsPage";
import TeacherDashboardPage from "./pages/TeacherDashboardPage";
import TeacherLoginPage from "./pages/TeacherLoginPage";
import TeacherSignupPage from "./pages/TeacherSignupPage";

export default function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          {/* Student Auth */}
          <Route path="/login" element={<LoginPage />} />
          <Route path="/signup" element={<SignupPage />} />

          {/* Teacher Auth */}
          <Route path="/teacher/login" element={<TeacherLoginPage />} />
          <Route path="/teacher/signup" element={<TeacherSignupPage />} />

          {/* Student Assessment Routes */}
          <Route
            path="/student/dashboard"
            element={
              <ProtectedRoute requiredRole="student">
                <StudentDashboardPage />
              </ProtectedRoute>
            }
          />
          <Route
            path="/student/assessments/:assessmentId"
            element={
              <ProtectedRoute requiredRole="student">
                <StudentTestPage />
              </ProtectedRoute>
            }
          />
          <Route
            path="/dashboard"
            element={
              <ProtectedRoute>
                <DashboardPage />
              </ProtectedRoute>
            }
          />

          {/* Teacher Routes */}
          <Route
            path="/teacher/dashboard"
            element={
              <ProtectedRoute requiredRole="teacher">
                <TeacherDashboardPage />
              </ProtectedRoute>
            }
          />
          <Route
            path="/teacher/assessments/:assessmentId/edit"
            element={
              <ProtectedRoute requiredRole="teacher">
                <AssessmentBuilderPage />
              </ProtectedRoute>
            }
          />
          <Route
            path="/teacher/assessments/:assessmentId/analytics"
            element={
              <ProtectedRoute requiredRole="teacher">
                <TeacherAnalyticsPage />
              </ProtectedRoute>
            }
          />
          <Route
            path="/teacher/assessments/:assessmentId/students/:participantId"
            element={
              <ProtectedRoute requiredRole="teacher">
                <StudentDetailPage />
              </ProtectedRoute>
            }
          />

          {/* Shared Authorized Leaderboard */}
          <Route
            path="/assessments/:assessmentId/leaderboard"
            element={
              <ProtectedRoute>
                <LeaderboardPage />
              </ProtectedRoute>
            }
          />

          <Route path="*" element={<Navigate to="/student/dashboard" replace />} />
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  );
}
