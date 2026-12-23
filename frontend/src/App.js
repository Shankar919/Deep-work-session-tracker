import React, { useEffect, useState } from "react";
import axios from "axios";

const api = axios.create({ baseURL: "/sessions" });

function parseUtcTimestamp(timestamp) {
  return /(?:Z|[+-]\d{2}:\d{2})$/i.test(timestamp) ? timestamp : `${timestamp}Z`;
}

function formatIstTimestamp(timestamp) {
  return new Intl.DateTimeFormat("en-IN", {
    timeZone: "Asia/Kolkata",
    dateStyle: "medium",
    timeStyle: "short",
  }).format(new Date(parseUtcTimestamp(timestamp)));
}

export function formatCountdown(minutes, focusedSeconds, snapshotAt, now = Date.now()) {
  const snapshot = snapshotAt ? new Date(parseUtcTimestamp(snapshotAt)).getTime() : now;
  const elapsedSinceSnapshot = Math.max(0, Math.floor((now - snapshot) / 1000));
  const elapsed = focusedSeconds + elapsedSinceSnapshot;
  const remaining = Math.max(minutes * 60 - elapsed, 0);
  const mins = Math.floor(remaining / 60);
  const secs = remaining % 60;
  return `${mins}:${String(secs).padStart(2, "0")}`;
}

function formatDuration(seconds) {
  const safeSeconds = Math.max(0, Math.floor(seconds || 0));
  const hours = Math.floor(safeSeconds / 3600);
  const minutes = Math.floor((safeSeconds % 3600) / 60);
  const remainingSeconds = safeSeconds % 60;
  if (hours) return `${hours}h ${minutes}m`;
  if (minutes) return `${minutes}m ${remainingSeconds}s`;
  return `${remainingSeconds}s`;
}

function getErrorMessage(error, fallback) {
  const detail = error.response?.data?.detail;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    const messages = detail.map((item) => item.msg || item).filter(Boolean);
    if (messages.length) return messages.join("; ");
  }
  return fallback;
}

export default function App() {
  const [form, setForm] = useState({ title: "", goal: "", duration: 25 });
  const [sessions, setSessions] = useState([]);
  const [summary, setSummary] = useState(null);
  const [selected, setSelected] = useState(null);
  const [reason, setReason] = useState("");
  const [error, setError] = useState("");
  const [currentTime, setCurrentTime] = useState(Date.now());

  const loadHistory = async () => {
    try {
      const response = await api.get("/history");
      setSessions(response.data.sessions);
      setSummary(response.data.summary);
    } catch (err) {
      setError(getErrorMessage(err, "Could not load sessions"));
    }
  };

  useEffect(() => {
    loadHistory();
  }, []);

  useEffect(() => {
    const timer = window.setInterval(() => setCurrentTime(Date.now()), 1000);
    return () => window.clearInterval(timer);
  }, []);

  const schedule = async (event) => {
    event.preventDefault();
    setError("");
    try {
      await api.post("/", {
        title: form.title,
        goal: form.goal,
        scheduled_duration: Number(form.duration),
      });
      setForm({ title: "", goal: "", duration: 25 });
      await loadHistory();
    } catch (err) {
      setError(getErrorMessage(err, "Could not schedule session"));
    }
  };

  const action = async (sessionId, operation, body) => {
    setError("");
    try {
      await api.patch(`/${sessionId}/${operation}`, body);
      await loadHistory();
      setReason("");
    } catch (err) {
      setError(getErrorMessage(err, `Could not ${operation} session`));
    }
  };

  return (
    <main className="container">
      <header className="page-header">
        <div className="brand-mark" aria-hidden="true">DW</div>
        <div>
          <p className="eyebrow">FOCUS WITH INTENTION</p>
          <h1>Deep Work Session Tracker</h1>
          <p className="page-intro">Make space for focused work, one session at a time.</p>
        </div>
      </header>

      {error && <p className="error" role="alert">{error}</p>}

      <form className="card schedule-card" onSubmit={schedule}>
        <div className="section-heading">
          <div>
            <p className="eyebrow">PLAN YOUR NEXT BLOCK</p>
            <h2>Schedule a session</h2>
          </div>
        </div>
        <div className="form-grid">
          <label>
            Session title
            <input
              required
              value={form.title}
              onChange={(event) => setForm({ ...form, title: event.target.value })}
              placeholder="e.g. Draft project proposal"
            />
          </label>
          <label>
            Duration
            <div className="duration-input">
              <input
                required
                type="number"
                min="1"
                max="1440"
                value={form.duration}
                onChange={(event) => setForm({ ...form, duration: event.target.value })}
              />
              <span>minutes</span>
            </div>
          </label>
          <label className="goal-field">
            Goal
            <textarea
              required
              value={form.goal}
              onChange={(event) => setForm({ ...form, goal: event.target.value })}
              placeholder="What will you finish in this session?"
            />
          </label>
        </div>
        <button className="primary-button schedule-button" type="submit">Schedule session <span aria-hidden="true">→</span></button>
      </form>

      <section className="summary-section" aria-labelledby="summary-heading">
        <div className="section-heading summary-heading">
          <div>
            <p className="eyebrow">YOUR PROGRESS</p>
            <h2 id="summary-heading">Focus at a glance</h2>
          </div>
        </div>
        <div className="stats-grid">
          <article className="stat-card stat-focus">
            <span className="stat-icon" aria-hidden="true">◷</span>
            <p>Total focused</p>
            <strong>{summary ? formatDuration(summary.total_focused_seconds) : "—"}</strong>
          </article>
          <article className="stat-card stat-paused">
            <span className="stat-icon" aria-hidden="true">Ⅱ</span>
            <p>Total paused</p>
            <strong>{summary ? formatDuration(summary.total_paused_seconds) : "—"}</strong>
          </article>
          <article className="stat-card stat-completion">
            <span className="stat-icon" aria-hidden="true">↗</span>
            <p>Completion rate</p>
            <strong>{summary ? `${Math.round(summary.completion_ratio * 100)}%` : "—"}</strong>
          </article>
          <article className="stat-card stat-interruptions">
            <span className="stat-icon" aria-hidden="true">↻</span>
            <p>Total pauses</p>
            <strong>{summary ? summary.total_pauses : "—"}</strong>
          </article>
        </div>
      </section>

      <section className="card history-card">
        <div className="section-heading history-heading">
          <div>
            <p className="eyebrow">REVIEW YOUR WORK</p>
            <h2>Session history</h2>
          </div>
          <span className="session-count">{summary ? summary.total_sessions : sessions.length} sessions</span>
        </div>
        {sessions.length === 0 ? (
          <div className="empty-state">
            <span aria-hidden="true">✦</span>
            <h3>Your next focus block starts here</h3>
            <p>Schedule a session above to begin building your focus history.</p>
          </div>
        ) : (
          <div className="session-list">
            {sessions.map((session) => (
              <article className="session" key={session.id}>
                <div className="session-main">
                  <div className="session-title-row">
                    <h3>{session.title}</h3>
                    <span className={`status-badge status-${session.status}`}>{session.status}</span>
                  </div>
                  <p className="session-description">
                    {session.scheduled_duration} min planned
                    <span>·</span>
                    {formatDuration(session.focused_seconds)} focused
                    <span>·</span>
                    {formatDuration(session.paused_seconds)} paused
                  </p>
                  {session.interruptions?.length > 0 && (
                    <p className="pause-reasons">
                      <strong>Pause reasons:</strong> {session.interruptions.map((interruption) => interruption.reason).join(", ")}
                    </p>
                  )}
                  {session.status === "active" && (
                    <div className="timer-panel" aria-live="polite">
                      <span>TIME REMAINING</span>
                      <strong className="timer">
                        {formatCountdown(
                          session.scheduled_duration,
                          session.focused_seconds,
                          session.focus_snapshot_at,
                          currentTime
                        )}
                      </strong>
                    </div>
                  )}
                  <p className="session-timeline">
                    {[
                      ["Created", session.created_at],
                      ["Started", session.start_time],
                      ["Ended", session.end_time],
                    ]
                      .filter(([, timestamp]) => timestamp)
                      .map(([label, timestamp]) => `${label} ${formatIstTimestamp(timestamp)}`)
                      .join(" · ")}
                  </p>
                </div>
                <div className="actions">
                  {session.status === "scheduled" && (
                    <button className="primary-button" onClick={() => action(session.id, "start")}>Start</button>
                  )}
                  {session.status === "active" && (
                    <>
                      <input
                        aria-label={`Pause reason for ${session.title}`}
                        value={selected === session.id ? reason : ""}
                        onFocus={() => setSelected(session.id)}
                        onChange={(event) => setReason(event.target.value)}
                        placeholder="Why are you pausing?"
                      />
                      <button className="secondary-button" onClick={() => action(session.id, "pause", { reason })}>Pause</button>
                      <button className="complete-button" onClick={() => action(session.id, "complete")}>Complete</button>
                    </>
                  )}
                  {session.status === "paused" && (
                    <>
                      <button className="primary-button" onClick={() => action(session.id, "resume")}>Resume</button>
                      <button className="complete-button" onClick={() => action(session.id, "complete")}>Complete</button>
                    </>
                  )}
                </div>
              </article>
            ))}
          </div>
        )}
      </section>
    </main>
  );
}
