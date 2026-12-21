import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import DashboardPage from "../pages/DashboardPage";
import { api } from "../services/api";

vi.mock("../context/AuthContext", () => ({
  useAuth: () => ({
    profile: { name: "Test Student", email: "student@example.com" },
    firebaseUser: { uid: "u1", email: "student@example.com" },
    getIdToken: vi.fn().mockResolvedValue("mock-token"),
    logout: vi.fn(),
  }),
}));

vi.mock("../services/api", () => ({
  api: {
    getSessionStatus: vi.fn(),
    startSession: vi.fn(),
    endSession: vi.fn(),
    executeCode: vi.fn(),
  },
}));

describe("DashboardPage", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    localStorage.clear();
    document.documentElement.requestFullscreen = vi.fn().mockResolvedValue(undefined);
    document.exitFullscreen = vi.fn().mockResolvedValue(undefined);
  });

  it("renders cooldown state when backend reports active cooldown", async () => {
    api.getSessionStatus.mockResolvedValue({ cooldown_remaining: 125 });

    render(
      <MemoryRouter>
        <DashboardPage />
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByRole("button", { name: /Cooldown: 02:05/i })).toBeDisabled();
    });
  });

  it("starts session, executes code via Judge0 API, and renders stdout", async () => {
    api.getSessionStatus.mockResolvedValue({ cooldown_remaining: 0 });
    api.startSession.mockResolvedValue({ success: true, session_id: "sess-1" });
    api.executeCode.mockResolvedValue({
      success: true,
      execution_id: "exec-1",
      stdout: "42\n",
      stderr: "",
      compile_output: "",
      status_description: "Accepted",
      time: "0.01",
      memory: 3000,
      is_error: false,
    });

    render(
      <MemoryRouter>
        <DashboardPage />
      </MemoryRouter>
    );

    const startBtn = await screen.findByRole("button", { name: "Start Session" });
    fireEvent.click(startBtn);

    const editor = await screen.findByPlaceholderText(/Write your Python code here/i);
    fireEvent.change(editor, { target: { value: "print(42)" } });

    const runBtn = screen.getByRole("button", { name: /Run/i });
    fireEvent.click(runBtn);

    await waitFor(() => {
      expect(screen.getByText("42")).toBeInTheDocument();
      expect(screen.getByText("Accepted")).toBeInTheDocument();
    });
  });
});
