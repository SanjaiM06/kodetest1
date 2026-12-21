import { Navigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";

export default function ProtectedRoute({ children, requiredRole = null }) {
  const { firebaseUser, profile, loading } = useAuth();

  if (loading) {
    return <div className="loading-screen">Loading KodeTest...</div>;
  }

  if (!firebaseUser) {
    return <Navigate to={requiredRole === "teacher" ? "/teacher/login" : "/login"} replace />;
  }

  if (requiredRole && profile && profile.role !== requiredRole) {
    return (
      <Navigate
        to={profile.role === "teacher" ? "/teacher/dashboard" : "/student/dashboard"}
        replace
      />
    );
  }

  return children;
}
