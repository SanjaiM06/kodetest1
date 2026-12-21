import { describe, expect, it } from "vitest";
import {
  getPasswordStrength,
  isValidEmail,
  isValidMobile,
  passwordSuggestion,
} from "../utils/validation";

describe("validation helpers", () => {
  it("validates email format", () => {
    expect(isValidEmail("user@example.com")).toBe(true);
    expect(isValidEmail("invalid-email")).toBe(false);
  });

  it("validates 10-digit mobile numbers", () => {
    expect(isValidMobile("9876543210")).toBe(true);
    expect(isValidMobile("+91 9876543210")).toBe(true);
    expect(isValidMobile("12345")).toBe(false);
  });

  it("scores password strength accurately", () => {
    expect(getPasswordStrength("abc").label).toBe("Weak");
    expect(getPasswordStrength("Abcdef12").label).toBe("Medium");
    expect(getPasswordStrength("Abcdef12!").label).toBe("Strong");
    expect(passwordSuggestion("Abcdef12!")).toContain("strong password");
  });
});
