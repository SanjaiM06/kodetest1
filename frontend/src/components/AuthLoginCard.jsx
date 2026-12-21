import { useState } from "react";
import { Link } from "react-router-dom";
import PasswordInput from "./PasswordInput";
import { useAuth } from "../context/AuthContext";
import { friendlyFirebaseError, isValidEmail } from "../utils/validation";

export default function AuthLoginCard({
  expectedRole,
  title,
  subtitle,
  emailId,
  passwordId,
  emailPlaceholder,
  submitLabel,
  firebaseWarning,
  primaryFooter,
  secondaryFooter,
  onSuccess,
}) {
  const { loginWithEmail, loginWithGoogle, isFirebaseConfigured } = useAuth();

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [emailError, setEmailError] = useState("");
  const [passwordError, setPasswordError] = useState("");
  const [formError, setFormError] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [googleLoading, setGoogleLoading] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setEmailError("");
    setPasswordError("");
    setFormError("");

    const trimmedEmail = email.trim();
    let hasError = false;

    if (!trimmedEmail) {
      setEmailError("Email is required.");
      hasError = true;
    } else if (!isValidEmail(trimmedEmail)) {
      setEmailError("Enter a valid email address.");
      hasError = true;
    }

    if (!password) {
      setPasswordError("Password is required.");
      hasError = true;
    }

    if (hasError) return;

    setSubmitting(true);
    try {
      await loginWithEmail(trimmedEmail, password, expectedRole);
      onSuccess();
    } catch (err) {
      setFormError(friendlyFirebaseError(err));
      setSubmitting(false);
    }
  };

  const handleGoogleSignIn = async () => {
    setFormError("");
    setGoogleLoading(true);
    try {
      await loginWithGoogle(expectedRole);
      onSuccess();
    } catch (err) {
      if (err?.code === "auth/popup-closed-by-user") {
        setGoogleLoading(false);
        return;
      }
      setFormError(friendlyFirebaseError(err));
      setGoogleLoading(false);
    }
  };

  return (
    <div className="auth-wrapper">
      <div className="auth-card">
        <h1>{title}</h1>
        <p className="auth-subtitle">{subtitle}</p>

        {!isFirebaseConfigured && firebaseWarning && (
          <div className="form-error" role="alert">
            {firebaseWarning}
          </div>
        )}

        {formError && (
          <div className="form-error" role="alert">
            {formError}
          </div>
        )}

        <form onSubmit={handleSubmit} noValidate>
          <div className="form-group">
            <label htmlFor={emailId}>Email</label>
            <input
              type="email"
              id={emailId}
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder={emailPlaceholder}
              autoComplete="email"
            />
            {emailError && <div className="field-error">{emailError}</div>}
          </div>

          <div className="form-group">
            <label htmlFor={passwordId}>Password</label>
            <PasswordInput
              id={passwordId}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="Your password"
            />
            {passwordError && <div className="field-error">{passwordError}</div>}
          </div>

          <button type="submit" disabled={submitting || googleLoading}>
            {submitting ? "Please wait..." : submitLabel}
          </button>
        </form>

        <div className="auth-divider">
          <span>OR</span>
        </div>

        <button
          type="button"
          className="btn-google"
          onClick={handleGoogleSignIn}
          disabled={submitting || googleLoading}
        >
          <svg width="18" height="18" viewBox="0 0 48 48" xmlns="http://www.w3.org/2000/svg">
            <path
              fill="#FFC107"
              d="M43.6 20.5H42V20H24v8h11.3C33.9 32.7 29.4 36 24 36c-6.6 0-12-5.4-12-12s5.4-12 12-12c3.1 0 5.9 1.2 8 3.1l5.7-5.7C34.5 6.1 29.5 4 24 4 12.9 4 4 12.9 4 24s8.9 20 20 20 20-8.9 20-20c0-1.3-.1-2.7-.4-3.5z"
            />
            <path
              fill="#FF3D00"
              d="M6.3 14.7l6.6 4.8C14.6 15.9 18.9 13 24 13c3.1 0 5.9 1.2 8 3.1l5.7-5.7C34.5 6.1 29.5 4 24 4c-7.7 0-14.4 4.4-17.7 10.7z"
            />
            <path
              fill="#4CAF50"
              d="M24 44c5.3 0 10.2-2 13.9-5.4l-6.4-5.4C29.5 34.9 26.9 36 24 36c-5.4 0-9.9-3.3-11.3-8H6.4C9.6 39.5 16.2 44 24 44z"
            />
            <path
              fill="#1976D2"
              d="M43.6 20.5H42V20H24v8h11.3c-1.1 3-3.2 5.4-6 6.9v.1l6.4 5.4C35.5 40.6 44 34.9 44 24c0-1.3-.1-2.7-.4-3.5z"
            />
          </svg>
          <span>{googleLoading ? "Please wait..." : "Continue with Google"}</span>
        </button>

        {primaryFooter && (
          <p className="auth-footer">
            {primaryFooter.text} <Link to={primaryFooter.to}>{primaryFooter.linkLabel}</Link>
          </p>
        )}
        {secondaryFooter && (
          <p className="auth-footer" style={{ marginTop: "8px" }}>
            {secondaryFooter.text} <Link to={secondaryFooter.to}>{secondaryFooter.linkLabel}</Link>
          </p>
        )}
      </div>
    </div>
  );
}
