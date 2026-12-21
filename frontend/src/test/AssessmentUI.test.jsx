import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import LeetCodeTestPanel from "../components/LeetCodeTestPanel";
import StudentDashboardPage from "../pages/StudentDashboardPage";
import StudentTestPage from "../pages/StudentTestPage";
import TeacherDashboardPage from "../pages/TeacherDashboardPage";
import { api } from "../services/api";

vi.mock("@monaco-editor/react", () => ({
  default: ({ value, onChange }) => (
    <textarea
      aria-label="Monaco Code Editor"
      value={value}
      onChange={(e) => onChange(e.target.value)}
    />
  ),
}));

const mockGetIdToken = vi.fn().mockResolvedValue("mock-token");
const mockLogout = vi.fn();

vi.mock("../context/AuthContext", () => ({
  useAuth: () => ({
    profile: { name: "Test User", email: "user@example.com", role: "student" },
    firebaseUser: { uid: "u1", email: "user@example.com" },
    getIdToken: mockGetIdToken,
    logout: mockLogout,
  }),
}));

vi.mock("../services/api", () => ({
  api: {
    studentGetAttempts: vi.fn().mockResolvedValue([]),
    teacherListAssessments: vi.fn().mockResolvedValue([
      {
        id: "a1",
        title: "Midterm Python",
        description: "",
        duration_minutes: 60,
        is_published: true,
        is_active: true,
        total_marks: 50,
        question_count: 2,
        participant_count: 5,
        access_code: "12345678",
        created_at: new Date().toISOString(),
      },
    ]),
    studentGetWorkspace: vi.fn().mockResolvedValue({
      assessment_id: "a1",
      participant_id: "p1",
      title: "LeetCode Lab",
      instructions: "",
      duration_minutes: 30,
      remaining_seconds: 1800,
      sequential_navigation: false,
      violation_limit: 3,
      violation_action: "terminate",
      violation_count: 0,
      status: "in_progress",
      show_results_immediately: true,
      total_marks: 20,
      total_score: 0,
      questions: [
        {
          id: "q1",
          order_index: 0,
          title: "Second Largest Distinct",
          difficulty: "Easy",
          description: "Find the second largest distinct integer.",
          problem_statement: "",
          input_format: "",
          output_format: "",
          constraints: "1 <= len(nums) <= 10^5",
          sample_input: "",
          sample_output: "",
          execution_mode: "function",
          function_name: "second_largest",
          function_params: [{ name: "nums", type: "list[int]" }],
          return_type: "int",
          starter_code: "def second_largest(nums):\n    pass\n",
          points: 20,
          public_test_cases: [
            { index: 0, input_args: { nums: [12, 35, 1, 10, 34, 1] }, expected_output: 34 },
          ],
        },
      ],
      submissions: {},
    }),
    studentRunCode: vi.fn().mockResolvedValue({
      success: true,
      execution_mode: "function",
      status_description: "Accepted",
      time: "0.01",
      memory: 3200,
      is_error: false,
      global_error: "",
      passed_count: 1,
      total_count: 1,
      public_results: [
        {
          index: 0,
          input_args: { nums: [12, 35, 1, 10, 34, 1] },
          expected_output: 34,
          actual_output: 34,
          passed: true,
          stdout: "",
          error: "",
        },
      ],
    }),
  },
}));

describe("Teacher & Student Dashboards + LeetCode Workspace", () => {
  it("renders StudentDashboardPage with 8-digit code join form", async () => {
    render(
      <MemoryRouter>
        <StudentDashboardPage />
      </MemoryRouter>
    );

    expect(screen.getByText("Join Coding Assessment")).toBeInTheDocument();
    expect(screen.getByPlaceholderText(/8-digit code/i)).toBeInTheDocument();
    await waitFor(() => {
      expect(api.studentGetAttempts).toHaveBeenCalled();
    });
  });

  it("renders TeacherDashboardPage with assessments and 8-digit access code", async () => {
    render(
      <MemoryRouter>
        <TeacherDashboardPage />
      </MemoryRouter>
    );

    expect(screen.getByText("Create New Assessment")).toBeInTheDocument();
    await waitFor(() => {
      expect(screen.getByText("Midterm Python")).toBeInTheDocument();
      expect(screen.getByText("12345678")).toBeInTheDocument();
    });
  });

  it("renders LeetCode-style StudentTestPage with Monaco, Testcase tab, and Run results", async () => {
    render(
      <MemoryRouter initialEntries={["/student/assessments/a1"]}>
        <Routes>
          <Route path="/student/assessments/:assessmentId" element={<StudentTestPage />} />
        </Routes>
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByText("1. Second Largest Distinct")).toBeInTheDocument();
    });
    expect(screen.getByText("Easy")).toBeInTheDocument();
    expect(screen.getByText("Testcase")).toBeInTheDocument();
    expect(screen.getByText("Test Result")).toBeInTheDocument();
    expect(screen.queryByLabelText("Standard Input (stdin)")).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /Run/i }));
    await waitFor(() => {
      expect(screen.getByText("Accepted")).toBeInTheDocument();
    });
  });

  it("renders Output, Messages, and Database tabs for stateful SQL tasks", () => {
    render(
      <LeetCodeTestPanel
        language="sql"
        sqlExecutionMode="stateful_database_task"
        result={{
          execution_mode: "sql_stateful",
          status_label: "Partially Accepted – 25/50 points",
          status_description: "Executed",
          is_error: false,
          query_results: [
            {
              columns: ["student_id", "name", "mark"],
              rows: [
                [101, "Arun", 75],
                [102, "Bala", 80],
              ],
            },
          ],
          statement_messages: [
            "Statement 1: Table created successfully.",
            "Statement 2: 2 row(s) inserted.",
            "Statement 3: 1 row(s) updated.",
            "Statement 4: SELECT returned 2 row(s).",
          ],
          stateful_tables: [
            {
              table_name: "students",
              columns: ["student_id", "name", "mark"],
              rows: [
                [101, "Arun", 75],
                [102, "Bala", 80],
              ],
            },
          ],
          validation_results: [
            { label: "Table students exists", passed: true, points: 25, max_points: 25 },
            { label: "Email column added", passed: false, points: 0, max_points: 25 },
          ],
        }}
      />
    );

    expect(screen.getByRole("button", { name: /^Output$/i })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Messages/i })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Database/i })).toBeInTheDocument();

    // Output tab shows status_label, validation checks, and SELECT result table
    expect(screen.getByText("Partially Accepted – 25/50 points")).toBeInTheDocument();
    expect(screen.getByText("Result #1 (2 rows)")).toBeInTheDocument();
    expect(screen.getByText("Arun")).toBeInTheDocument();
    expect(screen.getByText("Table students exists")).toBeInTheDocument();

    // Messages tab shows statement messages
    fireEvent.click(screen.getByRole("button", { name: /Messages/i }));
    expect(screen.getByText("Statement 1: Table created successfully.")).toBeInTheDocument();
    expect(screen.getByText("Statement 3: 1 row(s) updated.")).toBeInTheDocument();

    // Database tab shows created tables
    fireEvent.click(screen.getByRole("button", { name: /Database/i }));
    expect(screen.getByText("Table: students (2 rows)")).toBeInTheDocument();
    expect(screen.getByText("Bala")).toBeInTheDocument();
  });
});
