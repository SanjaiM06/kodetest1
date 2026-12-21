function formatCooldown(seconds) {
  const mins = String(Math.floor(seconds / 60)).padStart(2, "0");
  const secs = String(seconds % 60).padStart(2, "0");
  return `${mins}:${secs}`;
}

export default function LandingCard({
  cooldownRemaining,
  violationNotice,
  starting,
  onStart,
}) {
  const isCoolingDown = cooldownRemaining > 0;

  return (
    <div className="landing-content">
      <div className="start-card">
        <h1>Coding Test Environment</h1>
        <p className="start-card-desc">
          Click below to enter the secure compiler. Right-click, copy/paste, and
          devtools keys are disabled. Leaving this window — switching apps/tabs
          (Alt+Tab) or exiting fullscreen — will end your session and trigger a
          10-minute cooldown.
        </p>

        {violationNotice && (
          <div className="violation-toast" role="alert">
            {violationNotice}
          </div>
        )}

        <button
          type="button"
          className="btn-start-large"
          disabled={isCoolingDown || starting}
          onClick={onStart}
        >
          {starting
            ? "Starting..."
            : isCoolingDown
              ? `Start (Cooldown: ${formatCooldown(cooldownRemaining)})`
              : "Start Session"}
        </button>
      </div>
    </div>
  );
}
