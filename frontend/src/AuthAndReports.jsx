import { useCallback, useEffect, useState } from "react";

const ALL_MUDRAS = [
  { name: "Pataka", group: "Asamyuta" },
  { name: "Tripataka", group: "Asamyuta" },
  { name: "Ardhapataka", group: "Asamyuta" },
  { name: "Kartarimukha 1", group: "Asamyuta" },
  { name: "Kartarimukha 2", group: "Asamyuta" },
  { name: "Mayura", group: "Asamyuta" },
  { name: "Ardhacandra", group: "Asamyuta" },
  { name: "Arala", group: "Asamyuta" },
  { name: "Sukatunda", group: "Asamyuta" },
  { name: "Musti", group: "Asamyuta" },
  { name: "Sikhara", group: "Asamyuta" },
  { name: "Kapittha", group: "Asamyuta" },
  { name: "Katakamukha 1", group: "Asamyuta" },
  { name: "Katakamukha 2", group: "Asamyuta" },
  { name: "Katakamukha 3", group: "Asamyuta" },
  { name: "Suci", group: "Asamyuta" },
  { name: "Candrakala", group: "Asamyuta" },
  { name: "Padmakosa", group: "Asamyuta" },
  { name: "Sarpasiras", group: "Asamyuta" },
  { name: "Mrgasirsa", group: "Asamyuta" },
  { name: "Simhamukha", group: "Asamyuta" },
  { name: "Kangula 1", group: "Asamyuta" },
  { name: "Kangula 2", group: "Asamyuta" },
  { name: "Alapadma", group: "Asamyuta" },
  { name: "Catura", group: "Asamyuta" },
  { name: "Bhramara", group: "Asamyuta" },
  { name: "Hamsasya", group: "Asamyuta" },
  { name: "Hamsapaksa", group: "Asamyuta" },
  { name: "Samdamsa", group: "Asamyuta" },
  { name: "Mukula", group: "Asamyuta" },
  { name: "Tamracuda", group: "Asamyuta" },
  { name: "Trisula 1", group: "Asamyuta" },
  { name: "Trisula 2", group: "Asamyuta" },
  { name: "Vyaghra / Urnanabha", group: "Asamyuta" },
  { name: "Ardhasuci", group: "Asamyuta" },
  { name: "Bana", group: "Asamyuta" },
  { name: "Palli", group: "Asamyuta" },
  { name: "Pralambha", group: "Asamyuta" },
  { name: "Trilinga", group: "Asamyuta" },
  { name: "Ardha Kangula", group: "Asamyuta" },
  { name: "Anjali", group: "Samyuta" },
  { name: "Kapota", group: "Samyuta" },
  { name: "Karkata", group: "Samyuta" },
  { name: "Svastika", group: "Samyuta" },
  { name: "Dolahasta", group: "Samyuta" },
  { name: "Puspaputa", group: "Samyuta" },
  { name: "Utsanga 1", group: "Samyuta" },
  { name: "Utsanga 2", group: "Samyuta" },
  { name: "Sivalinga", group: "Samyuta" },
  { name: "Katakavardhana", group: "Samyuta" },
  { name: "Kartarisvastika", group: "Samyuta" },
  { name: "Sakata", group: "Samyuta" },
  { name: "Sankha", group: "Samyuta" },
  { name: "Cakra", group: "Samyuta" },
  { name: "Samputa", group: "Samyuta" },
  { name: "Pasa", group: "Samyuta" },
  { name: "Kilaka", group: "Samyuta" },
  { name: "Matsya", group: "Samyuta" },
  { name: "Kurma", group: "Samyuta" },
  { name: "Varaha", group: "Samyuta" },
  { name: "Garuda", group: "Samyuta" },
  { name: "Nagabandha", group: "Samyuta" },
  { name: "Khatva", group: "Samyuta" },
  { name: "Bherunda", group: "Samyuta" },
  { name: "Avahittha", group: "Samyuta" },
];

function formatRoleLabel(role) {
  if (role === "super_admin") return "Super Admin";
  if (role === "admin") return "Admin";
  return "Student";
}

function formatTime(isoString) {
  if (!isoString) return "";
  const timePart = isoString.split("T")[1] || "";
  return timePart.slice(0, 5);
}

export function LoginPage({ apiUrl, onLoginSuccess }) {
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(event) {
    event.preventDefault();
    setError("");
    setSubmitting(true);
    try {
      const cleanUsername = username.trim().replace(/^@+/, "");
      const response = await fetch(`${apiUrl}/api/auth/login`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ username: cleanUsername, password }),
      });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) {
        throw new Error(
          data.detail ||
            `Login failed (HTTP ${response.status}). Check that the backend server is up and VITE_API_URL is set if hosted separately.`
        );
      }
      onLoginSuccess(data.access_token, data.user);
      setUsername("");
      setPassword("");
    } catch (err) {
      if (err.name === "TypeError") {
        setError(
          `Cannot reach backend server (${apiUrl}). Check that the backend service is running.`
        );
      } else {
        setError(err.message || "Could not sign in.");
      }
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="login-screen video-page">
      <video
        ref={(el) => {
          if (el) {
            el.defaultMuted = true;
            el.muted = true;
            el.play().catch(() => {});
          }
        }}
        className="global-dance-video"
        autoPlay
        muted
        loop
        playsInline
        preload="auto"
        aria-hidden="true"
      >
        <source src="/mudratalk_clean_dance_video.mp4" type="video/mp4" />
      </video>

      <div className="portal-modal-card login-screen-card" role="main" aria-labelledby="login-page-title">
        <div className="login-brand-row">
          <span className="brand-icon" aria-hidden="true">M</span>
          <div>
            <strong>MUDRATALK</strong>
            <small>Indian Classical Dance · AI</small>
          </div>
        </div>

        <div className="portal-modal-head">
          <div>
            <span className="eyebrow">STUDENT · ADMIN · SUPER ADMIN</span>
            <h3 id="login-page-title">Sign in to continue</h3>
          </div>
        </div>

        <p className="portal-muted">
          Enter the username and password issued by your Super Admin to access MudraTalk.
        </p>

        <form onSubmit={handleSubmit} className="portal-form">
          <label className="portal-field">
            <span>Username</span>
            <input
              type="text"
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              placeholder="e.g. karthik or superadmin"
              autoComplete="username"
              autoFocus
              required
            />
          </label>

          <label className="portal-field">
            <span>Password</span>
            <div className="password-input-wrap">
              <input
                type={showPassword ? "text" : "password"}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="Enter your password"
                autoComplete="current-password"
                required
              />
              <button
                type="button"
                className="password-toggle-btn"
                onClick={() => setShowPassword((v) => !v)}
              >
                {showPassword ? "Hide" : "Show"}
              </button>
            </div>
          </label>

          {error && <p className="portal-error">{error}</p>}

          <button type="submit" className="primary-button portal-submit-btn" disabled={submitting}>
            {submitting ? "Signing in..." : "Sign in →"}
          </button>
        </form>

        <p className="portal-note">
          Only the Super Admin can create accounts or reset passwords.
        </p>
      </div>
    </div>
  );
}

export function StudentReportPanel({
  apiUrl,
  token,
  studentId = null,
  refreshKey = 0,
  onPracticeMudra,
}) {
  const [dateFilter, setDateFilter] = useState("today");
  const [viewMode, setViewMode] = useState("timeline"); // "timeline" | "mastery"
  const [report, setReport] = useState(null);
  const [error, setError] = useState("");
  const [downloading, setDownloading] = useState(false);

  useEffect(() => {
    if (!token) return undefined;
    let cancelled = false;
    const base = studentId
      ? `${apiUrl}/api/admin/students/${studentId}/report`
      : `${apiUrl}/api/reports/my`;
    fetch(`${base}?date_filter=${encodeURIComponent(dateFilter)}`, {
      headers: { Authorization: `Bearer ${token}` },
    })
      .then(async (response) => {
        const data = await response.json();
        if (!response.ok) throw new Error(data.detail || "Could not load mudra report.");
        if (!cancelled) {
          setError("");
          setReport(data);
        }
      })
      .catch((err) => {
        if (!cancelled) setError(err.message || "Failed to load report.");
      });
    return () => {
      cancelled = true;
    };
  }, [apiUrl, token, studentId, dateFilter, refreshKey]);

  const loading = !report && !error;

  async function handleDownloadCsv() {
    if (!token || studentId) return;
    setDownloading(true);
    try {
      const response = await fetch(`${apiUrl}/api/reports/my/csv`, {
        headers: { Authorization: `Bearer ${token}` },
      });
      if (!response.ok) throw new Error("Could not export CSV.");
      const blob = await response.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `mudratalk_report_${new Date().toISOString().slice(0, 10)}.csv`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
    } catch (err) {
      setError(err.message);
    } finally {
      setDownloading(false);
    }
  }

  const summary = report?.summary;
  const learnedSet = new Set((report?.mudra_mastery || []).map((m) => m.mudra_name));
  const remainingMudras = ALL_MUDRAS.filter((m) => !learnedSet.has(m.name));
  const progressPct = summary
    ? Math.min(100, Math.round((summary.total_unique_mudras / summary.total_possible_mudras) * 100))
    : 0;

  return (
    <div className="report-shell printable-report">
      <div className="report-header-row">
        <div>
          <span className="eyebrow">STUDENT LEARNING REPORT</span>
          <h3>
            {report?.student?.full_name
              ? `${report.student.full_name} (${report.student.username})`
              : "Mudra Progress Report"}
          </h3>
          <p className="portal-muted">
            Track mudras learned today, past practice sessions, and overall mastery.
          </p>
        </div>

        <div className="report-actions no-print">
          {!studentId && (
            <button
              type="button"
              className="secondary-button"
              onClick={handleDownloadCsv}
              disabled={downloading || !report}
            >
              {downloading ? "Exporting..." : "Download CSV"}
            </button>
          )}
          <button type="button" className="primary-button" onClick={() => window.print()} disabled={!report}>
            Print / Save PDF
          </button>
        </div>
      </div>

      {error && <p className="portal-error">{error}</p>}

      {loading && !report ? (
        <p className="portal-muted">Loading mudra report...</p>
      ) : (
        summary && (
          <>
            <div className="report-stats-grid">
              <div className="report-stat-card">
                <span>LEARNED TODAY</span>
                <strong>{summary.learned_today_count}</strong>
                <small>{summary.today_sessions} practice logs today</small>
              </div>
              <div className="report-stat-card">
                <span>TOTAL MASTERED</span>
                <strong>
                  {summary.total_unique_mudras} / {summary.total_possible_mudras}
                </strong>
                <div className="report-progress-bar">
                  <div style={{ width: `${progressPct}%` }} />
                </div>
              </div>
              <div className="report-stat-card">
                <span>AVG ACCURACY</span>
                <strong>{summary.avg_accuracy}%</strong>
                <small>{summary.total_sessions} total sessions</small>
              </div>
              <div className="report-stat-card">
                <span>STREAK</span>
                <strong>{summary.streak_days} {summary.streak_days === 1 ? "day" : "days"}</strong>
                <small>Consistent practice</small>
              </div>
            </div>

            <div className="report-controls-bar no-print">
              <div className="report-filter-pills">
                {[
                  { id: "today", label: "Today" },
                  { id: "past", label: "Past Days" },
                  { id: "7days", label: "Last 7 Days" },
                  { id: "all", label: "All Time" },
                ].map((tab) => (
                  <button
                    key={tab.id}
                    type="button"
                    className={`portal-pill ${dateFilter === tab.id && viewMode === "timeline" ? "active" : ""}`}
                    onClick={() => {
                      setViewMode("timeline");
                      setDateFilter(tab.id);
                    }}
                  >
                    {tab.label}
                  </button>
                ))}
                <button
                  type="button"
                  className={`portal-pill ${viewMode === "mastery" ? "active" : ""}`}
                  onClick={() => setViewMode("mastery")}
                >
                  Mastery & Remaining ({remainingMudras.length})
                </button>
              </div>
            </div>

            {viewMode === "timeline" ? (
              <div className="report-timeline">
                {report.history_by_date.length === 0 ? (
                  <div className="portal-empty-box">
                    <strong>
                      {dateFilter === "today"
                        ? "No mudras logged yet today."
                        : "No mudra practice history found for this range."}
                    </strong>
                    <p>
                      Practice a mudra in front of the camera or mark a mudra as learned in the Mudra Library to record it here.
                    </p>
                  </div>
                ) : (
                  report.history_by_date.map((dayGroup) => (
                    <div className="report-day-block" key={dayGroup.date}>
                      <div className="report-day-title">
                        <strong>
                          {dayGroup.date === summary.today_date ? `Today · ${dayGroup.date}` : dayGroup.date}
                        </strong>
                        <span>{dayGroup.entries.length} entries</span>
                      </div>

                      <div className="report-table-wrap">
                        <table className="portal-table">
                          <thead>
                            <tr>
                              <th>Time</th>
                              <th>Mudra</th>
                              <th>Group</th>
                              <th>Mode</th>
                              <th>Accuracy</th>
                            </tr>
                          </thead>
                          <tbody>
                            {dayGroup.entries.map((entry) => (
                              <tr key={entry.id}>
                                <td>{formatTime(entry.practiced_at)}</td>
                                <td><strong>{entry.mudra_name}</strong></td>
                                <td>{entry.mudra_group}</td>
                                <td>
                                  <span className="mode-badge">{entry.mode}</span>
                                </td>
                                <td>
                                  <span className="accuracy-badge">{entry.accuracy}%</span>
                                </td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    </div>
                  ))
                )}
              </div>
            ) : (
              <div className="mastery-split">
                <div className="report-day-block">
                  <div className="report-day-title">
                    <strong>Learned Mudras ({report.mudra_mastery.length})</strong>
                  </div>
                  {report.mudra_mastery.length === 0 ? (
                    <p className="portal-muted">No mudras learned yet.</p>
                  ) : (
                    <div className="report-table-wrap">
                      <table className="portal-table">
                        <thead>
                          <tr>
                            <th>Mudra</th>
                            <th>Group</th>
                            <th>Attempts</th>
                            <th>Best Score</th>
                            <th>First Learned</th>
                            <th>Last Practiced</th>
                          </tr>
                        </thead>
                        <tbody>
                          {report.mudra_mastery.map((item) => (
                            <tr key={item.mudra_name}>
                              <td><strong>{item.mudra_name}</strong></td>
                              <td>{item.mudra_group}</td>
                              <td>{item.attempts}</td>
                              <td><span className="accuracy-badge">{item.best_accuracy}%</span></td>
                              <td>{item.first_learned}</td>
                              <td>{item.last_practiced}</td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  )}
                </div>

                <div className="report-day-block">
                  <div className="report-day-title">
                    <strong>Not Yet Learned ({remainingMudras.length})</strong>
                  </div>
                  <div className="remaining-mudras-grid">
                    {remainingMudras.map((m) => (
                      <button
                        key={m.name}
                        type="button"
                        className="remaining-mudra-chip"
                        onClick={() => onPracticeMudra?.(m.name, m.group)}
                        title="Jump to Mudra Library"
                      >
                        <span>{m.name}</span>
                        <small>{m.group}</small>
                      </button>
                    ))}
                  </div>
                </div>
              </div>
            )}
          </>
        )
      )}
    </div>
  );
}

export function AdminPanel({ apiUrl, token }) {
  const [students, setStudents] = useState(null);
  const [search, setSearch] = useState("");
  const [selectedStudentId, setSelectedStudentId] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    let cancelled = false;
    fetch(`${apiUrl}/api/admin/students`, {
      headers: { Authorization: `Bearer ${token}` },
    })
      .then(async (response) => {
        const data = await response.json();
        if (!response.ok) throw new Error(data.detail || "Could not load students.");
        if (!cancelled) {
          setError("");
          setStudents(data.students || []);
        }
      })
      .catch((err) => {
        if (!cancelled) setError(err.message);
      });
    return () => {
      cancelled = true;
    };
  }, [apiUrl, token]);

  const loading = students === null && !error;
  const filtered = (students || []).filter((s) =>
    `${s.full_name} ${s.username}`.toLowerCase().includes(search.toLowerCase())
  );

  if (selectedStudentId) {
    return (
      <div>
        <button
          type="button"
          className="secondary-button no-print"
          style={{ marginBottom: "18px" }}
          onClick={() => setSelectedStudentId(null)}
        >
          ← Back to all students
        </button>
        <StudentReportPanel apiUrl={apiUrl} token={token} studentId={selectedStudentId} />
      </div>
    );
  }

  return (
    <div className="report-shell">
      <div className="report-header-row">
        <div>
          <span className="eyebrow">ADMIN · STUDENT PROGRESS</span>
          <h3>Student Mudra Reports</h3>
          <p className="portal-muted">
            Inspect what each student learned today and across past sessions.
          </p>
        </div>

        <input
          type="search"
          className="portal-search-input"
          placeholder="Search student name or username..."
          value={search}
          onChange={(e) => setSearch(e.target.value)}
        />
      </div>

      {error && <p className="portal-error">{error}</p>}

      {loading ? (
        <p className="portal-muted">Loading students...</p>
      ) : filtered.length === 0 ? (
        <div className="portal-empty-box">
          <strong>No student accounts found.</strong>
          <p>Ask the Super Admin to create student usernames and passwords.</p>
        </div>
      ) : (
        <div className="report-table-wrap">
          <table className="portal-table">
            <thead>
              <tr>
                <th>Student</th>
                <th>Username</th>
                <th>Today</th>
                <th>Total Mudras</th>
                <th>Avg Accuracy</th>
                <th>Last Practiced</th>
                <th>Report</th>
              </tr>
            </thead>
            <tbody>
              {filtered.map((student) => (
                <tr key={student.id}>
                  <td><strong>{student.full_name}</strong></td>
                  <td>{student.username}</td>
                  <td>{student.learned_today}</td>
                  <td>{student.total_mudras} / 65</td>
                  <td><span className="accuracy-badge">{student.avg_accuracy}%</span></td>
                  <td>{student.last_practiced || "—"}</td>
                  <td>
                    <button
                      type="button"
                      className="portal-pill active"
                      onClick={() => setSelectedStudentId(student.id)}
                    >
                      View Report
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

export function SuperAdminPanel({ apiUrl, token, currentUser }) {
  const [overview, setOverview] = useState(null);
  const [users, setUsers] = useState([]);
  const [fullName, setFullName] = useState("");
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [role, setRole] = useState("student");
  const [statusMessage, setStatusMessage] = useState("");
  const [error, setError] = useState("");
  const [creating, setCreating] = useState(false);
  const [resetTargetId, setResetTargetId] = useState(null);
  const [newPassword, setNewPassword] = useState("");
  const [reloadTick, setReloadTick] = useState(0);

  useEffect(() => {
    let cancelled = false;
    Promise.all([
      fetch(`${apiUrl}/api/super-admin/overview`, {
        headers: { Authorization: `Bearer ${token}` },
      }),
      fetch(`${apiUrl}/api/super-admin/users`, {
        headers: { Authorization: `Bearer ${token}` },
      }),
    ])
      .then(async ([ovRes, usersRes]) => {
        const ovData = await ovRes.json();
        const usersData = await usersRes.json();
        if (!ovRes.ok) throw new Error(ovData.detail || "Could not load overview.");
        if (!usersRes.ok) throw new Error(usersData.detail || "Could not load users.");
        if (!cancelled) {
          setError("");
          setOverview(ovData);
          setUsers(usersData.users || []);
        }
      })
      .catch((err) => {
        if (!cancelled) setError(err.message);
      });
    return () => {
      cancelled = true;
    };
  }, [apiUrl, token, reloadTick]);

  const loadData = useCallback(() => {
    setReloadTick((t) => t + 1);
  }, []);

  async function handleCreateUser(event) {
    event.preventDefault();
    setError("");
    setStatusMessage("");
    setCreating(true);
    try {
      const response = await fetch(`${apiUrl}/api/super-admin/users`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify({
          full_name: fullName.trim(),
          username: username.trim(),
          password,
          role,
        }),
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "Could not create user.");
      setStatusMessage(
        `Created ${formatRoleLabel(data.user.role)} account "${data.user.username}".`
      );
      setFullName("");
      setUsername("");
      setPassword("");
      setRole("student");
      loadData();
    } catch (err) {
      setError(err.message);
    } finally {
      setCreating(false);
    }
  }

  async function updateUser(userId, payload, successText) {
    setError("");
    setStatusMessage("");
    try {
      const response = await fetch(`${apiUrl}/api/super-admin/users/${userId}`, {
        method: "PATCH",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify(payload),
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "Update failed.");
      setStatusMessage(successText);
      setResetTargetId(null);
      setNewPassword("");
      loadData();
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <div className="report-shell">
      <div className="report-header-row">
        <div>
          <span className="eyebrow">SUPER ADMIN · ACCESS & ACCOUNTS</span>
          <h3>User & Credential Management</h3>
          <p className="portal-muted">
            Only Super Admin can create usernames and passwords for Students and Admins.
          </p>
        </div>
      </div>

      {overview && (
        <div className="report-stats-grid">
          <div className="report-stat-card">
            <span>STUDENTS</span>
            <strong>{overview.total_students}</strong>
            <small>Registered learners</small>
          </div>
          <div className="report-stat-card">
            <span>ADMINS</span>
            <strong>{overview.total_admins}</strong>
            <small>Teachers / Reviewers</small>
          </div>
          <div className="report-stat-card">
            <span>ACTIVE TODAY</span>
            <strong>{overview.active_today}</strong>
            <small>Practiced mudras today</small>
          </div>
          <div className="report-stat-card">
            <span>TOTAL LOGS</span>
            <strong>{overview.total_practice_logs}</strong>
            <small>All-time mudra practices</small>
          </div>
        </div>
      )}

      <form onSubmit={handleCreateUser} className="superadmin-create-card">
        <h4>Create New Username & Password</h4>
        <div className="superadmin-form-grid">
          <label className="portal-field">
            <span>Full Name</span>
            <input
              type="text"
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              placeholder="e.g. Ananya Sharma"
              required
            />
          </label>

          <label className="portal-field">
            <span>Username</span>
            <input
              type="text"
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              placeholder="e.g. ananya01"
              minLength={3}
              required
            />
          </label>

          <label className="portal-field">
            <span>Password (min 6 chars)</span>
            <input
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="Assign password"
              minLength={6}
              required
            />
          </label>

          <label className="portal-field">
            <span>Role</span>
            <select value={role} onChange={(e) => setRole(e.target.value)}>
              <option value="student">Student</option>
              <option value="admin">Admin (Teacher)</option>
              <option value="super_admin">Super Admin</option>
            </select>
          </label>
        </div>

        <button type="submit" className="primary-button" disabled={creating}>
          {creating ? "Creating..." : "+ Create Account"}
        </button>
      </form>

      {statusMessage && <p className="portal-success">{statusMessage}</p>}
      {error && <p className="portal-error">{error}</p>}

      <div className="report-day-block">
        <div className="report-day-title">
          <strong>All Accounts ({users.length})</strong>
        </div>

        <div className="report-table-wrap">
          <table className="portal-table">
            <thead>
              <tr>
                <th>Name</th>
                <th>Username</th>
                <th>Role</th>
                <th>Status</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              {users.map((u) => {
                const isSelf = u.id === currentUser?.id;
                return (
                  <tr key={u.id}>
                    <td><strong>{u.full_name}</strong></td>
                    <td>{u.username}</td>
                    <td>
                      <select
                        className="portal-inline-select"
                        value={u.role}
                        disabled={isSelf}
                        onChange={(e) =>
                          updateUser(
                            u.id,
                            { role: e.target.value },
                            `Updated ${u.username} role to ${formatRoleLabel(e.target.value)}.`
                          )
                        }
                      >
                        <option value="student">Student</option>
                        <option value="admin">Admin</option>
                        <option value="super_admin">Super Admin</option>
                      </select>
                    </td>
                    <td>
                      <span className={`status-pill ${u.is_active ? "on" : "off"}`}>
                        {u.is_active ? "Active" : "Disabled"}
                      </span>
                    </td>
                    <td>
                      <div className="portal-row-actions">
                        {!isSelf && (
                          <button
                            type="button"
                            className="portal-pill"
                            onClick={() =>
                              updateUser(
                                u.id,
                                { is_active: !u.is_active },
                                `${u.is_active ? "Disabled" : "Enabled"} ${u.username}.`
                              )
                            }
                          >
                            {u.is_active ? "Disable" : "Enable"}
                          </button>
                        )}
                        <button
                          type="button"
                          className="portal-pill"
                          onClick={() => {
                            setResetTargetId(resetTargetId === u.id ? null : u.id);
                            setNewPassword("");
                          }}
                        >
                          Reset Password
                        </button>
                      </div>

                      {resetTargetId === u.id && (
                        <div className="inline-reset-box">
                          <input
                            type="text"
                            placeholder="New password (min 6)"
                            value={newPassword}
                            onChange={(e) => setNewPassword(e.target.value)}
                          />
                          <button
                            type="button"
                            className="portal-pill active"
                            disabled={newPassword.length < 6}
                            onClick={() =>
                              updateUser(
                                u.id,
                                { password: newPassword },
                                `Password reset for ${u.username}.`
                              )
                            }
                          >
                            Save
                          </button>
                        </div>
                      )}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
