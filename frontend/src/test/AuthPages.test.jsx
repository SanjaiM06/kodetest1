import { fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import LoginPage from "../pages/LoginPage";
import SignupPage from "../pages/SignupPage";

vi.mock("../context/AuthContext", () => ({
  useAuth: () => ({
    firebaseUser: null,
    isFirebaseConfigured: true,
    loginWithEmail: vi.fn(),
    loginWithGoogle: vi.fn(),
    signupWithEmail: vi.fn(),
  }),
}));

describe("Auth pages", () => {
  it("shows validation errors on empty login submit", () => {
    render(
      <MemoryRouter>
        <LoginPage />
      </MemoryRouter>
    );

    fireEvent.click(screen.getByRole("button", { name: /log in/i }));
    expect(screen.getByText("Email is required.")).toBeInTheDocument();
    expect(screen.getByText("Password is required.")).toBeInTheDocument();
  });

  it("shows password strength meter on signup page", () => {
    render(
      <MemoryRouter>
        <SignupPage />
      </MemoryRouter>
    );

    const pwInput = screen.getByLabelText("Password");
    fireEvent.change(pwInput, { target: { value: "StrongPass1!" } });
    expect(screen.getByText("Strength: Strong")).toBeInTheDocument();
  });
});
