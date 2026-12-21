import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import PasswordInput from "../components/PasswordInput";
import { useAuth } from "../context/AuthContext";
import {
  friendlyFirebaseError,
  getPasswordStrength,
  validateCommonSignupFields,
} from "../utils/validation";

export default function TeacherSignupPage() {
  const navigate = useNavigate();
  const { firebaseUser, profile, registerTeacherWithEmail } = useAuth();

  const [name, setName] = useState("");
  const [department, setDepartment] = useState("");
  const [institution, setInstitution] = useState("");
  const [inviteCode, setInviteCode] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [errors, setErrors] = useState({});
  const [formError, setFormError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    if (firebaseUser && profile?.role === "teacher") {
      navigate("/teacher/dashboard", { replace: true });
    }
  }, [firebaseUser, profile, navigate]);

  const strength = getPasswordStrength(password);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setErrors({});
    setFormError("");

    const { nextErrors, trimmedName, trimmedEmail } = validateCommonSignupFields({
      name,
      email,
      password,
      confirmPassword,
      nameRequiredMessage: "Full name is required.",
      requireConfirmValue: false,
    });

    if (Object.keys(nextErrors).length > 0) {
      setErrors(nextErrors);
      return;
    }

    setSubmitting(true);
    try {
      await registerTeacherWithEmail({
        name: trimmedName,
        department: department.trim(),
        institution: institution.trim(),
        inviteCode: inviteCode.trim(),
        email: trimmedEmail,
        password,
      });
      navigate("/teacher/dashboard", { replace: true });
    } catch (err) {
      setFormError(friendlyFirebaseError(err));
      setSubmitting(false);
    }
  };

  return (
    <div className="auth-wrapper">
      <div className="auth-card">
        <h1>Teacher Registration</h1>
        <p className="auth-subtitle">Create an instructor account on KodeTest</p>

        {formError && (
          <div className="form-error" role="alert">
            {formError}
          </div>
        )}

        <form onSubmit={handleSubmit} noValidate>
          <div className="form-group">
            <label htmlFor="tName">Full Name</label>
            <input
              type="text"
              id="tName"
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="Dr. Alan Turing"
            />
            {errors.name && <div className="field-error">{errors.name}</div>}
          </div>

          <div className="form-group">
            <label htmlFor="tDept">Department (Optional)</label>
            <input
              type="text"
              id="tDept"
              value={department}
              onChange={(e) => setDepartment(e.target.value)}
              placeholder="Computer Science"
            />
          </div>

          <div className="form-group">
            <label htmlFor="tInst">Institution (Optional)</label>
            <input
              type="text"
              id="tInst"
              value={institution}
              onChange={(e) => setInstitution(e.target.value)}
              placeholder="State University"
            />
          </div>

          <div className="form-group">
            <label htmlFor="tInvite">Teacher Invite Code (if required by admin)</label>
            <input
              type="text"
              id="tInvite"
              value={inviteCode}
              onChange={(e) => setInviteCode(e.target.value)}
              placeholder="Optional invite code"
            />
          </div>

          <div className="form-group">
            <label htmlFor="tEmail">Email</label>
            <input
              type="email"
              id="tEmail"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="instructor@university.edu"
            />
            {errors.email && <div className="field-error">{errors.email}</div>}
          </div>

          <div className="form-group">
            <label htmlFor="tPass">Password</label>
            <PasswordInput
              id="tPass"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="Create a strong password"
              autoComplete="new-password"
            />
            <div className="strength-track">
              <div
                className="strength-fill"
                style={{
                  width: password ? `${(strength.score / 5) * 100}%` : "0%",
                  background: strength.color,
                }}
              />
            </div>
            {password && (
              <div className="strength-label">Strength: {strength.label}</div>
            )}
            {errors.password && <div className="field-error">{errors.password}</div>}
          </div>

          <div className="form-group">
            <label htmlFor="tConfirm">Confirm Password</label>
            <PasswordInput
              id="tConfirm"
              value={confirmPassword}
              onChange={(e) => setConfirmPassword(e.target.value)}
              placeholder="Re-enter password"
              autoComplete="new-password"
            />
            {errors.confirm && <div className="field-error">{errors.confirm}</div>}
          </div>

          <button type="submit" disabled={submitting}>
            {submitting ? "Please wait..." : "Register as Teacher"}
          </button>
        </form>

        <p className="auth-footer">
          Already registered? <Link to="/teacher/login">Teacher Log in</Link>
        </p>
        <p className="auth-footer" style={{ marginTop: "8px" }}>
          Student? <Link to="/signup">Student Sign up</Link>
        </p>
      </div>
    </div>
  );
}
