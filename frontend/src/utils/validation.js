export function isValidEmail(email) {
  const pattern = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
  return pattern.test(email);
}

export function isValidMobile(mobile) {
  const cleaned = mobile.replace(/[\s-]/g, "");
  const pattern = /^(\+\d{1,3})?\d{10}$/;
  return pattern.test(cleaned);
}

export function getPasswordStrength(password) {
  let score = 0;
  if (password.length >= 8) score++;
  if (/[a-z]/.test(password)) score++;
  if (/[A-Z]/.test(password)) score++;
  if (/[0-9]/.test(password)) score++;
  if (/[^A-Za-z0-9]/.test(password)) score++;

  if (score <= 2) return { label: "Weak", score, color: "#e74c3c" };
  if (score <= 4) return { label: "Medium", score, color: "#e6b800" };
  return { label: "Strong", score, color: "#2ecc71" };
}

export function passwordSuggestion(password) {
  const missing = [];
  if (password.length < 8) missing.push("at least 8 characters");
  if (!/[A-Z]/.test(password)) missing.push("an uppercase letter");
  if (!/[a-z]/.test(password)) missing.push("a lowercase letter");
  if (!/[0-9]/.test(password)) missing.push("a number");
  if (!/[^A-Za-z0-9]/.test(password)) missing.push("a special character (!@#$...)");

  if (missing.length === 0) return "Great! This is a strong password.";
  return "Add: " + missing.join(", ");
}

export function friendlyFirebaseError(error) {
  const code = error?.code || "";
  const map = {
    "auth/email-already-in-use": "An account with this email already exists.",
    "auth/invalid-email": "That email address doesn't look valid.",
    "auth/weak-password": "Password is too weak. Please choose a stronger one.",
    "auth/user-not-found": "No account found with this email.",
    "auth/wrong-password": "Incorrect password. Please try again.",
    "auth/invalid-credential": "Incorrect email or password.",
    "auth/too-many-requests": "Too many attempts. Please wait a moment and try again.",
    "auth/popup-blocked": "Google sign-in popup was blocked by your browser. Please allow popups and try again.",
    "auth/account-exists-with-different-credential": "An account already exists with this email using a different sign-in method.",
    "auth/network-request-failed": "Network error. Please check your internet connection and try again.",
  };
  return map[code] || error?.message || "Something went wrong. Please try again.";
}

export function validateCommonSignupFields({
  name,
  email,
  password,
  confirmPassword,
  nameRequiredMessage = "Name is required.",
  requireConfirmValue = false,
}) {
  const nextErrors = {};
  const trimmedName = (name || "").trim();
  const trimmedEmail = (email || "").trim();
  const strength = getPasswordStrength(password || "");

  if (!trimmedName) nextErrors.name = nameRequiredMessage;

  if (!trimmedEmail) {
    nextErrors.email = "Email is required.";
  } else if (!isValidEmail(trimmedEmail)) {
    nextErrors.email = "Enter a valid email address.";
  }

  if (!password) {
    nextErrors.password = "Password is required.";
  } else if (strength.score < 3) {
    nextErrors.password = `Password is too weak. ${passwordSuggestion(password)}`;
  }

  if (requireConfirmValue && !confirmPassword) {
    nextErrors.confirm = "Please confirm your password.";
  } else if (password !== confirmPassword) {
    nextErrors.confirm = "Passwords do not match.";
  }

  return { nextErrors, trimmedName, trimmedEmail };
}
