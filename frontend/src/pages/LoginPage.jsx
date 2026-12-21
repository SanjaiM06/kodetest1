import { useEffect } from "react";
import { useNavigate } from "react-router-dom";
import AuthLoginCard from "../components/AuthLoginCard";
import { useAuth } from "../context/AuthContext";

export default function LoginPage() {
  const navigate = useNavigate();
  const { firebaseUser, profile } = useAuth();

  useEffect(() => {
    if (firebaseUser && profile) {
      navigate(profile.role === "teacher" ? "/teacher/dashboard" : "/student/dashboard", {
        replace: true,
      });
    }
  }, [firebaseUser, profile, navigate]);

  return (
    <AuthLoginCard
      expectedRole="student"
      title="Student Login"
      subtitle="Log in to join assessments and practice Python"
      emailId="loginEmail"
      passwordId="loginPassword"
      emailPlaceholder="you@example.com"
      submitLabel="Log In"
      firebaseWarning={
        <>
          Firebase is not configured. Copy <code>frontend/.env.example</code> to{" "}
          <code>frontend/.env</code> and add your Firebase Web App keys.
        </>
      }
      primaryFooter={{
        text: "Don't have an account?",
        to: "/signup",
        linkLabel: "Student Sign up",
      }}
      secondaryFooter={{
        text: "Are you an instructor?",
        to: "/teacher/login",
        linkLabel: "Teacher Login",
      }}
      onSuccess={() => navigate("/student/dashboard", { replace: true })}
    />
  );
}
