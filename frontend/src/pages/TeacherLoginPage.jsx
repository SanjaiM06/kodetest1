import { useEffect } from "react";
import { useNavigate } from "react-router-dom";
import AuthLoginCard from "../components/AuthLoginCard";
import { useAuth } from "../context/AuthContext";

export default function TeacherLoginPage() {
  const navigate = useNavigate();
  const { firebaseUser, profile } = useAuth();

  useEffect(() => {
    if (firebaseUser && profile?.role === "teacher") {
      navigate("/teacher/dashboard", { replace: true });
    }
  }, [firebaseUser, profile, navigate]);

  return (
    <AuthLoginCard
      expectedRole="teacher"
      title="Teacher Login"
      subtitle="Sign in to manage KodeTest assessments & analytics"
      emailId="teacherEmail"
      passwordId="teacherPassword"
      emailPlaceholder="instructor@university.edu"
      submitLabel="Log In as Teacher"
      firebaseWarning={
        <>
          Firebase is not configured. Check <code>frontend/.env</code>.
        </>
      }
      primaryFooter={{
        text: "Need a teacher account?",
        to: "/teacher/signup",
        linkLabel: "Teacher Sign up",
      }}
      secondaryFooter={{
        text: "Student?",
        to: "/login",
        linkLabel: "Go to Student Login",
      }}
      onSuccess={() => navigate("/teacher/dashboard", { replace: true })}
    />
  );
}
