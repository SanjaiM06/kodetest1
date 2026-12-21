import { useCallback, useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import CodeEditor from "../components/CodeEditor";
import LandingCard from "../components/LandingCard";
import Navbar from "../components/Navbar";
import OutputConsole from "../components/OutputConsole";
import { useAuth } from "../context/AuthContext";
import { api } from "../services/api";

const COOLDOWN_STORAGE_KEY = "cooldown_end";

export default function DashboardPage() {
  const navigate = useNavigate();
  const { profile, firebaseUser, getIdToken, logout } = useAuth();

  const [sessionId, setSessionId] = useState(null);
  const [isSessionActive, setIsSessionActive] = useState(false);
  const [startingSession, setStartingSession] = useState(false);
  const [cooldownRemaining, setCooldownRemaining] = useState(0);
  const [violationNotice, setViolationNotice] = useState("");

  const [code, setCode] = useState("");
  const [stdin, setStdin] = useState("");
  const [running, setRunning] = useState(false);
  const [execResult, setExecResult] = useState(null);
  const [execError, setExecError] = useState("");

  const editorRef = useRef(null);
  const isQuittingRef = useRef(false);
  const isSessionActiveRef = useRef(false);
  const sessionIdRef = useRef(null);

  useEffect(() => {
    isSessionActiveRef.current = isSessionActive;
  }, [isSessionActive]);

  useEffect(() => {
    sessionIdRef.current = sessionId;
  }, [sessionId]);

  const applyCooldown = useCallback((seconds) => {
    if (seconds > 0) {
      const endMs = Date.now() + seconds * 1000;
      localStorage.setItem(COOLDOWN_STORAGE_KEY, String(endMs));
      setCooldownRemaining(seconds);
    } else {
      localStorage.removeItem(COOLDOWN_STORAGE_KEY);
      setCooldownRemaining(0);
    }
  }, []);

  // Fetch initial cooldown status from backend on dashboard mount
  useEffect(() => {
    let cancelled = false;
    async function loadStatus() {
      let remaining = 0;
      try {
        const token = await getIdToken();
        if (token) {
          const status = await api.getSessionStatus(token, true);
          remaining = status.cooldown_remaining || 0;
        }
      } catch {
        // Fallback to localStorage if backend is temporarily unreachable
      }

      const localEnd = localStorage.getItem(COOLDOWN_STORAGE_KEY);
      if (localEnd) {
        const localRemaining = Math.max(
          0,
          Math.ceil((parseInt(localEnd, 10) - Date.now()) / 1000)
        );
        if (localRemaining > remaining) {
          remaining = localRemaining;
        }
      }

      if (!cancelled) {
        applyCooldown(remaining);
      }
    }
    loadStatus();
    return () => {
      cancelled = true;
    };
  }, [getIdToken, applyCooldown]);

  // 1-second cooldown countdown
  useEffect(() => {
    if (cooldownRemaining <= 0) {
      localStorage.removeItem(COOLDOWN_STORAGE_KEY);
      return undefined;
    }

    const timer = setInterval(() => {
      setCooldownRemaining((prev) => {
        if (prev <= 1) {
          localStorage.removeItem(COOLDOWN_STORAGE_KEY);
          return 0;
        }
        return prev - 1;
      });
    }, 1000);

    return () => clearInterval(timer);
  }, [cooldownRemaining > 0]);

  const endSession = useCallback(
    async (violationReason = null) => {
      if (isQuittingRef.current) return;
      isQuittingRef.current = true;

      try {
        const token = await getIdToken();
        let cooldownSecs = 600;
        if (token) {
          const res = await api.endSession(
            token,
            sessionIdRef.current,
            violationReason
          );
          cooldownSecs = res.cooldown_seconds || 600;
        }

        if (document.fullscreenElement) {
          await document.exitFullscreen().catch(() => {});
        }

        setIsSessionActive(false);
        setSessionId(null);

        if (violationReason) {
          setViolationNotice(
            `Session Ended: ${violationReason}. Cooldown applied.`
          );
        }

        applyCooldown(cooldownSecs);
      } catch (err) {
        console.error("Error ending session:", err);
        setIsSessionActive(false);
        setSessionId(null);
        applyCooldown(600);
      } finally {
        isQuittingRef.current = false;
      }
    },
    [getIdToken, applyCooldown]
  );

  const handleStartSession = async () => {
    setViolationNotice("");
    setStartingSession(true);

    try {
      const token = await getIdToken();
      if (!token) {
        navigate("/login", { replace: true });
        return;
      }

      const data = await api.startSession(token);

      try {
        const docEl = document.documentElement;
        if (docEl.requestFullscreen) {
          await docEl.requestFullscreen();
        } else if (docEl.webkitRequestFullscreen) {
          await docEl.webkitRequestFullscreen();
        }
      } catch {
        await endSession("Fullscreen request failed");
        return;
      }

      setSessionId(data.session_id);
      setIsSessionActive(true);
      setExecResult(null);
      setExecError("");
      requestAnimationFrame(() => editorRef.current?.focus());
    } catch (err) {
      if (err.status === 403 && err.data?.remaining) {
        applyCooldown(err.data.remaining);
      } else if (err.status === 401) {
        navigate("/login", { replace: true });
      } else {
        setViolationNotice(err.message || "Could not start session.");
      }
    } finally {
      setStartingSession(false);
    }
  };

  // Best-effort browser anti-cheat monitoring (deterrence, not guaranteed security)
  useEffect(() => {
    const onFullscreenChange = () => {
      const fsEl = document.fullscreenElement || document.webkitFullscreenElement;
      if (isSessionActiveRef.current && !fsEl && !isQuittingRef.current) {
        endSession("Left fullscreen mode");
      }
    };

    const onBlur = () => {
      if (isSessionActiveRef.current && !isQuittingRef.current) {
        endSession("Switched windows or lost focus");
      }
    };

    const onVisibilityChange = () => {
      if (
        isSessionActiveRef.current &&
        document.visibilityState === "hidden" &&
        !isQuittingRef.current
      ) {
        endSession("Switched tabs or minimized browser");
      }
    };

    const preventEvent = (e) => e.preventDefault();

    const onBeforeInput = (e) => {
      if (
        e.inputType === "insertFromPaste" ||
        e.inputType === "insertFromPasteAsQuotation" ||
        e.inputType === "insertFromDrop"
      ) {
        e.preventDefault();
      }
    };

    const onKeyDown = (e) => {
      const key = e.key.toLowerCase();
      if (
        e.key === "F12" ||
        (e.ctrlKey && e.shiftKey && (key === "i" || key === "j" || key === "c")) ||
        (e.ctrlKey && key === "u") ||
        (e.ctrlKey && key === "r") ||
        (e.metaKey && key === "r") ||
        e.key === "F5"
      ) {
        e.preventDefault();
      }
    };

    document.addEventListener("fullscreenchange", onFullscreenChange);
    document.addEventListener("webkitfullscreenchange", onFullscreenChange);
    window.addEventListener("blur", onBlur);
    document.addEventListener("visibilitychange", onVisibilityChange);
    document.addEventListener("copy", preventEvent);
    document.addEventListener("paste", preventEvent);
    document.addEventListener("cut", preventEvent);
    document.addEventListener("contextmenu", preventEvent);
    document.addEventListener("beforeinput", onBeforeInput);
    document.addEventListener("dragover", preventEvent);
    document.addEventListener("drop", preventEvent);
    document.addEventListener("keydown", onKeyDown);

    return () => {
      document.removeEventListener("fullscreenchange", onFullscreenChange);
      document.removeEventListener("webkitfullscreenchange", onFullscreenChange);
      window.removeEventListener("blur", onBlur);
      document.removeEventListener("visibilitychange", onVisibilityChange);
      document.removeEventListener("copy", preventEvent);
      document.removeEventListener("paste", preventEvent);
      document.removeEventListener("cut", preventEvent);
      document.removeEventListener("contextmenu", preventEvent);
      document.removeEventListener("beforeinput", onBeforeInput);
      document.removeEventListener("dragover", preventEvent);
      document.removeEventListener("drop", preventEvent);
      document.removeEventListener("keydown", onKeyDown);
    };
  }, [endSession]);

  const handleRunCode = async () => {
    if (running) return;
    if (!code.trim()) {
      setExecResult(null);
      setExecError("Please write some code first.");
      return;
    }

    setRunning(true);
    setExecError("");
    setExecResult(null);

    try {
      const token = await getIdToken();
      if (!token) {
        navigate("/login", { replace: true });
        return;
      }

      const res = await api.executeCode(token, {
        code,
        stdin,
        sessionId,
      });
      setExecResult(res);
    } catch (err) {
      if (err.status === 401) {
        navigate("/login", { replace: true });
        return;
      }
      setExecError(err.message || "Code execution failed.");
    } finally {
      setRunning(false);
    }
  };

  const handleClearConsole = () => {
    setExecResult(null);
    setExecError("");
  };

  const handleLogout = async () => {
    if (isSessionActiveRef.current) {
      await endSession("Logged out");
    }
    await logout();
    navigate("/login", { replace: true });
  };

  const displayName =
    profile?.name || firebaseUser?.displayName || firebaseUser?.email || "User";

  if (!isSessionActive) {
    return (
      <div className="state-container">
        <Navbar
          name={displayName}
          role={profile?.role}
          onLogout={handleLogout}
          navLinks={[
            {
              to: profile?.role === "teacher" ? "/teacher/dashboard" : "/student/dashboard",
              label: "Assessments",
            },
          ]}
        />
        <LandingCard
          cooldownRemaining={cooldownRemaining}
          violationNotice={violationNotice}
          starting={startingSession}
          onStart={handleStartSession}
        />
      </div>
    );
  }

  return (
    <div className="state-container" id="compilerState">
      <nav className="compiler-nav">
        <div className="logo">
          Code<span>Test</span>
        </div>
        <div className="compiler-controls">
          <button
            type="button"
            className="compiler-btn btn-run-code"
            disabled={running}
            onClick={handleRunCode}
          >
            {running ? "⌛ Running" : "▶ Run"}
          </button>
          <button
            type="button"
            className="compiler-btn btn-clear-console"
            onClick={handleClearConsole}
          >
            Clear
          </button>
          <button
            type="button"
            className="compiler-btn btn-quit-session"
            onClick={() => endSession("Quit by user")}
          >
            Quit
          </button>
        </div>
      </nav>

      <main className="compiler-main">
        <CodeEditor
          code={code}
          onChange={setCode}
          onRunShortcut={handleRunCode}
          textareaRef={editorRef}
        />
        <OutputConsole
          stdin={stdin}
          onStdinChange={setStdin}
          running={running}
          result={execResult}
          errorMessage={execError}
        />
      </main>
    </div>
  );
}
