import { useEffect, useMemo, useState } from "react";
import "./App.css";

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || "http://localhost:8000";

async function apiRequest(path, { method = "GET", token, body } = {}) {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    method,
    headers: {
      "Content-Type": "application/json",
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    },
    ...(body ? { body: JSON.stringify(body) } : {}),
  });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(data.detail || "Request failed");
  }
  return data;
}

function App() {
  const [token, setToken] = useState("");
  const [role, setRole] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [isRegister, setIsRegister] = useState(false);
  const [authError, setAuthError] = useState("");
  const [candidates, setCandidates] = useState([]);
  const [selectedId, setSelectedId] = useState(null);
  const [detail, setDetail] = useState(null);
  const [summaryLoading, setSummaryLoading] = useState(false);
  const [summaryError, setSummaryError] = useState("");
  const [scoreForm, setScoreForm] = useState({ category: "technical", score: 3, note: "" });
  const [notesInput, setNotesInput] = useState("");
  const [filters, setFilters] = useState({ status: "", role_applied: "", skill: "", keyword: "", offset: 0, limit: 20 });
  const [total, setTotal] = useState(0);

  const canPrev = filters.offset > 0;
  const canNext = filters.offset + filters.limit < total;
  const queryString = useMemo(() => {
    const params = new URLSearchParams();
    Object.entries(filters).forEach(([key, value]) => {
      if (value !== "" && value !== null && value !== undefined) params.set(key, String(value));
    });
    return params.toString();
  }, [filters]);

  useEffect(() => {
    if (!token) return;
    apiRequest(`/candidates?${queryString}`, { token })
      .then((res) => {
        setCandidates(res.items);
        setTotal(res.total);
      })
      .catch(() => {});
  }, [token, queryString]);

  useEffect(() => {
    if (!token || !selectedId) return;
    apiRequest(`/candidates/${selectedId}`, { token })
      .then((res) => {
        setDetail(res);
        setNotesInput(res.internal_notes || "");
      })
      .catch(() => {});
  }, [token, selectedId]);

  async function handleAuth(event) {
    event.preventDefault();
    setAuthError("");
    try {
      const endpoint = isRegister ? "/auth/register" : "/auth/login";
      const res = await apiRequest(endpoint, { method: "POST", body: { email, password } });
      setToken(res.access_token);
      setRole(email.startsWith("admin") ? "admin" : "reviewer");
    } catch (err) {
      setAuthError(err.message);
    }
  }

  async function submitScore(event) {
    event.preventDefault();
    if (!selectedId) return;
    await apiRequest(`/candidates/${selectedId}/scores`, { method: "POST", token, body: scoreForm });
    const refreshed = await apiRequest(`/candidates/${selectedId}`, { token });
    setDetail(refreshed);
  }

  async function generateSummary() {
    if (!selectedId) return;
    setSummaryLoading(true);
    setSummaryError("");
    try {
      await apiRequest(`/candidates/${selectedId}/summary`, { method: "POST", token });
      const refreshed = await apiRequest(`/candidates/${selectedId}`, { token });
      setDetail(refreshed);
    } catch (err) {
      setSummaryError(err.message);
    } finally {
      setSummaryLoading(false);
    }
  }

  async function saveInternalNotes() {
    if (!selectedId || role !== "admin") return;
    await apiRequest(`/candidates/${selectedId}/internal-notes`, {
      method: "PATCH",
      token,
      body: { internal_notes: notesInput },
    });
    const refreshed = await apiRequest(`/candidates/${selectedId}`, { token });
    setDetail(refreshed);
  }

  if (!token) {
    return (
      <main className="app-shell">
        <section className="panel">
          <h1>Candidate Review Dashboard</h1>
          <form onSubmit={handleAuth} className="stack">
            <input value={email} onChange={(e) => setEmail(e.target.value)} placeholder="Email" required />
            <input
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="Password"
              type="password"
              required
            />
            {authError && <p className="error">{authError}</p>}
            <button type="submit">{isRegister ? "Register Reviewer" : "Login"}</button>
          </form>
          <button className="link-btn" onClick={() => setIsRegister((v) => !v)}>
            {isRegister ? "Already have an account? Login" : "Need an account? Register as reviewer"}
          </button>
          <p className="hint">Admin seed: admin@techkraft.local / admin123</p>
        </section>
      </main>
    );
  }

  return (
    <main className="app-shell">
      <section className="panel list-pane">
        <h2>Candidates</h2>
        <div className="filters">
          <input placeholder="Status" onChange={(e) => setFilters((f) => ({ ...f, status: e.target.value, offset: 0 }))} />
          <input placeholder="Role" onChange={(e) => setFilters((f) => ({ ...f, role_applied: e.target.value, offset: 0 }))} />
          <input placeholder="Skill" onChange={(e) => setFilters((f) => ({ ...f, skill: e.target.value, offset: 0 }))} />
          <input placeholder="Keyword" onChange={(e) => setFilters((f) => ({ ...f, keyword: e.target.value, offset: 0 }))} />
        </div>
        <ul>
          {candidates.map((candidate) => (
            <li key={candidate.id}>
              <button className="candidate-btn" onClick={() => setSelectedId(candidate.id)}>
                {candidate.name} - {candidate.role_applied} ({candidate.status})
              </button>
            </li>
          ))}
        </ul>
        <div className="pager">
          <button disabled={!canPrev} onClick={() => setFilters((f) => ({ ...f, offset: Math.max(0, f.offset - f.limit) }))}>
            Prev
          </button>
          <span>
            {filters.offset + 1}-{Math.min(filters.offset + filters.limit, total)} / {total}
          </span>
          <button disabled={!canNext} onClick={() => setFilters((f) => ({ ...f, offset: f.offset + f.limit }))}>
            Next
          </button>
        </div>
      </section>

      <section className="panel detail-pane">
        {detail ? (
          <>
            <h2>{detail.name}</h2>
            <p>{detail.email}</p>
            <p>Role: {detail.role_applied}</p>
            <p>Skills: {detail.skills.join(", ")}</p>
            <h3>Scores</h3>
            <ul>
              {detail.scores.map((score) => (
                <li key={score.id}>
                  {score.category}: {score.score} ({score.note || "no note"})
                </li>
              ))}
            </ul>

            <form className="stack" onSubmit={submitScore}>
              <h3>Submit Score</h3>
              <input
                value={scoreForm.category}
                onChange={(e) => setScoreForm((s) => ({ ...s, category: e.target.value }))}
                placeholder="Category"
              />
              <input
                value={scoreForm.score}
                type="number"
                min="1"
                max="5"
                onChange={(e) => setScoreForm((s) => ({ ...s, score: Number(e.target.value) }))}
              />
              <textarea value={scoreForm.note} onChange={(e) => setScoreForm((s) => ({ ...s, note: e.target.value }))} />
              <button type="submit">Submit</button>
            </form>

            <section>
              <h3>AI Summary</h3>
              <button onClick={generateSummary} disabled={summaryLoading}>
                {summaryLoading ? "Generating..." : "Generate Summary"}
              </button>
              {summaryError && <p className="error">{summaryError}</p>}
              <p>{detail.ai_summary || "No summary generated yet."}</p>
            </section>

            {role === "admin" && (
              <section className="stack">
                <h3>Internal Notes (Admin)</h3>
                <textarea value={notesInput} onChange={(e) => setNotesInput(e.target.value)} />
                <button onClick={saveInternalNotes}>Save Notes</button>
              </section>
            )}
          </>
        ) : (
          <p>Select a candidate from the list.</p>
        )}
      </section>
    </main>
  );
}

export default App;
