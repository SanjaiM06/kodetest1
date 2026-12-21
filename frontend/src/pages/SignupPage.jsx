import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import PasswordInput from "../components/PasswordInput";
import { useAuth } from "../context/AuthContext";
import {
  friendlyFirebaseError,
  getPasswordStrength,
  isValidMobile,
  passwordSuggestion,
  validateCommonSignupFields,
} from "../utils/validation";

export default function SignupPage() {
  const navigate = useNavigate();
  const { firebaseUser, profile, signupWithEmail, isFirebaseConfigured } = useAuth();

  const [name, setName] = useState("");
  const [mobile, setMobile] = useState("");
  const [rollNumber, setRollNumber] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");

  const [errors, setErrors] = useState({});
  const [formError, setFormError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    if (firebaseUser && profile) {
      navigate(profile.role === "teacher" ? "/teacher/dashboard" : "/student/dashboard", {
        replace: true,
      });
    }
  }, [firebaseUser, profile, navigate]);

  const strength = getPasswordStrength(password);
  const suggestion = password ? passwordSuggestion(password) : "";

  const handleSubmit = async (e) => {
    e.preventDefault();
    setErrors({});
    setFormError("");

    const trimmedMobile = mobile.trim();
    const { nextErrors, trimmedName, trimmedEmail } = validateCommonSignupFields({
      name,
      email,
      password,
      confirmPassword,
      nameRequiredMessage: "Name is required.",
      requireConfirmValue: true,
    });

    if (!trimmedMobile) {
      nextErrors.mobile = "Mobile number is required.";
    } else if (!isValidMobile(trimmedMobile)) {
      nextErrors.mobile = "Enter a valid 10-digit mobile number.";
    }

    if (Object.keys(nextErrors).length > 0) {
      setErrors(nextErrors);
      return;
    }

    setSubmitting(true);
    try {
      await signupWithEmail({
        name: trimmedName,
        mobile: trimmedMobile,
        rollNumber: rollNumber.trim(),
        email: trimmedEmail,
        password,
      });
      navigate("/student/dashboard", { replace: true });
    } catch (err) {
      setFormError(friendlyFirebaseError(err));
      setSubmitting(false);
    }
  };

  return (
    <div className="auth-wrapper">
      <div className="auth-card">
        <h1>Student Sign Up</h1>
        <p className="auth-subtitle">Create your student account for KodeTest</p>

        {!isFirebaseConfigured && (
          <div className="form-error" role="alert">
            Firebase is not configured. Copy <code>frontend/.env.example</code> to{" "}
            <code>frontend/.env</code> and add your Firebase Web App keys.
          </div>
        )}

        {formError && (
          <div className="form-error" role="alert">
            {formError}
          </div>
        )}

        <form onSubmit={handleSubmit} noValidate>
          <div className="form-group">
            <label htmlFor="name">Full Name</label>
            <input
              type="text"
              id="name"
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="Jane Doe"
              autoComplete="name"
            />
            {errors.name && <div className="field-error">{errors.name}</div>}
          </div>

          <div className="form-group">
            <label htmlFor="mobile">Mobile Number</label>
            <input
              type="tel"
              id="mobile"
              value={mobile}
              onChange={(e) => setMobile(e.target.value)}
              placeholder="9876543210"
              autoComplete="tel"
            />
            {errors.mobile && <div className="field-error">{errors.mobile}</div>}
          </div>

          <div className="form-group">
            <label htmlFor="rollNumber">Roll / Student ID (Optional)</label>
            <input
              type="text"
              id="rollNumber"
              value={rollNumber}
              onChange={(e) => setRollNumber(e.target.value)}
              placeholder="CS2026-042"
            />
          </div>

          <div className="form-group">
            <label htmlFor="email">Email</label>
            <input
              type="email"
              id="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="you@example.com"
              autoComplete="email"
            />
            {errors.email && <div className="field-error">{errors.email}</div>}
          </div>

          <div className="form-group">
            <label htmlFor="password">Password</label>
            <PasswordInput
              id="password"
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
              <>
                <div className="strength-label">Strength: {strength.label}</div>
                <div className="password-suggestion">{suggestion}</div>
              </>
            )}
            {errors.password && <div className="field-error">{errors.password}</div>}
          </div>

          <div className="form-group">
            <label htmlFor="confirmPassword">Confirm Password</label>
            <PasswordInput
              id="confirmPassword"
              value={confirmPassword}
              onChange={(e) => setConfirmPassword(e.target.value)}
              placeholder="Re-enter password"
              autoComplete="new-password"
            />
            {errors.confirm && <div className="field-error">{errors.confirm}</div>}
          </div>

          <button type="submit" disabled={submitting}>
            {submitting ? "Please wait..." : "Sign Up"}
          </button>
        </form>

        <p className="auth-footer">
          Already have an account? <Link to="/login">Student Log in</Link>
        </p>
        <p className="auth-footer" style={{ marginTop: "8px" }}>
          Instructor? <Link to="/teacher/signup">Register as Teacher</Link>
        </p>
      </div>
    </div>
  );
}
