"use client";

import { FormEvent, useEffect, useState } from "react";

type User = { id: string; external_subject: string; roles: string[] };
type Doc = { id: string; filename: string; status: string; summary: string | null; error: string | null; chunk_count: number; created_at: string };
type Source = { id: string; document_id: string; filename: string; locator: string; highlighted_text: string };
type Message = { question: string; answer: string; sources: Source[]; pending: boolean };

async function api<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`/api?path=${encodeURIComponent(path)}`, { cache: "no-store", ...init });
  if (!response.ok) {
    const error = await response.json().catch(() => ({}));
    throw new Error(error.detail || `Request failed (${response.status})`);
  }
  return response.status === 204 ? undefined as T : response.json();
}

export default function Home() {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [docs, setDocs] = useState<Doc[]>([]);
  const [selected, setSelected] = useState<Doc | null>(null);
  const [view, setView] = useState<"chat" | "docs" | "access">("chat");
  const [question, setQuestion] = useState("");
  const [messages, setMessages] = useState<Message[]>([]);
  const [asking, setAsking] = useState(false);
  const [source, setSource] = useState<Source | null>(null);
  const [roles, setRoles] = useState<string[]>([]);
  const [users, setUsers] = useState<User[]>([]);
  const [newUser, setNewUser] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [newRole, setNewRole] = useState("viewer");
  const [roleName, setRoleName] = useState("");
  const [grantRole, setGrantRole] = useState("viewer");
  const [grants, setGrants] = useState<string[]>([]);
  const [chunks, setChunks] = useState<{ ordinal: number; content: string; locator: string }[]>([]);
  const admin = user?.roles.includes("admin") ?? false;

  function refreshDocs() { api<Doc[]>("/documents").then(setDocs).catch((e) => setError(e.message)); }
  function refreshAdmin() {
    Promise.all([api<{ name: string }[]>("/admin/roles"), api<User[]>("/admin/users")])
      .then(([r, u]) => { setRoles(r.map((item) => item.name)); setUsers(u); })
      .catch((e) => setError(e.message));
  }
  useEffect(() => {
    api<User>("/auth/me").then((u) => {
      setUser(u); api<Doc[]>("/documents").then(setDocs);
      if (u.roles.includes("admin")) Promise.all([api<{ name: string }[]>("/admin/roles"), api<User[]>("/admin/users")]).then(([r, people]) => { setRoles(r.map((item) => item.name)); setUsers(people); });
    }).catch(() => {}).finally(() => setLoading(false));
  }, []);
  useEffect(() => {
    if (!selected) return;
    api<typeof chunks>(`/documents/${selected.id}/chunks`).then(setChunks).catch((e) => setError(e.message));
    if (admin) api<{ roles: string[] }>(`/documents/${selected.id}/grants`).then((r) => setGrants(r.roles)).catch((e) => setError(e.message));
  }, [selected, admin]);

  async function login(event: FormEvent) {
    event.preventDefault(); setError("");
    try {
      const u = await api<User>("/auth/login", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ username, password }) });
      setUser(u); setPassword(""); refreshDocs(); if (u.roles.includes("admin")) refreshAdmin();
    } catch (e) { setError((e as Error).message); }
  }
  async function logout() {
    await api("/auth/logout", { method: "POST" }).catch(() => {});
    setUser(null); setDocs([]); setSelected(null); setMessages([]); setSource(null); setView("chat");
  }
  async function upload(file: File | undefined) {
    if (!file) return;
    setError(""); const form = new FormData(); form.append("file", file);
    try { await api("/upload", { method: "POST", body: form }); refreshDocs(); }
    catch (e) { setError((e as Error).message); }
  }
  async function ask(event: FormEvent) {
    event.preventDefault(); const prompt = question.trim(); if (!prompt || asking) return;
    setQuestion(""); setAsking(true); setError("");
    const index = messages.length;
    setMessages((items) => [...items, { question: prompt, answer: "", sources: [], pending: true }]);
    try {
      const response = await fetch(`/api?path=${encodeURIComponent("/ask")}`, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ question: prompt }) });
      if (!response.ok || !response.body) throw new Error("Could not start the answer stream");
      const reader = response.body.getReader(); const decoder = new TextDecoder(); let buffer = "";
      while (true) {
        const { done, value } = await reader.read(); if (done) break;
        buffer += decoder.decode(value, { stream: true });
        const events = buffer.split("\n\n"); buffer = events.pop() || "";
        for (const eventText of events) {
          const line = eventText.split("\n").find((item) => item.startsWith("data: "));
          if (!line) continue;
          const item = JSON.parse(line.slice(6));
          if (item.type === "error") throw new Error(item.message);
          setMessages((items) => items.map((m, i) => i === index ? {
            ...m, answer: item.type === "answer" ? m.answer + item.text : m.answer,
            sources: item.type === "sources" ? item.sources : m.sources,
            pending: item.type === "done" ? false : m.pending,
          } : m));
        }
      }
      setMessages((items) => items.map((m, i) => i === index ? { ...m, pending: false } : m));
    } catch (e) { setMessages((items) => items.map((m, i) => i === index ? { ...m, answer: (e as Error).message, pending: false } : m)); }
    finally { setAsking(false); }
  }
  async function createUser(event: FormEvent) {
    event.preventDefault(); setError("");
    try { await api("/admin/users", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ username: newUser, password: newPassword, roles: [newRole] }) }); setNewUser(""); setNewPassword(""); refreshAdmin(); }
    catch (e) { setError((e as Error).message); }
  }
  async function createRole(event: FormEvent) {
    event.preventDefault(); setError("");
    try { await api("/admin/roles", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ name: roleName }) }); setRoleName(""); refreshAdmin(); }
    catch (e) { setError((e as Error).message); }
  }
  async function grant(role: string, method: "POST" | "DELETE") {
    if (!selected) return;
    try { const r = await api<{ roles: string[] }>(`/documents/${selected.id}/grants/${role}`, { method }); setGrants(r.roles); }
    catch (e) { setError((e as Error).message); }
  }

  if (loading) return <main className="entry"><div className="mark">D</div><p>Opening workspace…</p></main>;
  if (!user) return <main className="entry"><div className="login-card"><div className="brand"><span className="mark">D</span>DocMind</div><p className="eyebrow">YOUR DOCUMENT WORKSPACE</p><h1>Find answers in<br />your documents.</h1><p className="muted">Sign in to search the documents shared with you.</p><form onSubmit={login}><label>Username<input autoComplete="username" value={username} onChange={(e) => setUsername(e.target.value)} required /></label><label>Password<input type="password" autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} required /></label><button className="primary">Sign in <span>→</span></button></form>{error && <p role="alert" className="error">{error}</p>}<p className="login-foot">Local demo · Your administrator creates accounts</p></div></main>;

  return <div className="shell"><aside className="sidebar"><div className="brand"><span className="mark">D</span>DocMind</div><p className="side-label">WORKSPACE</p><nav aria-label="Main navigation"><button className={view === "chat" ? "nav active" : "nav"} onClick={() => setView("chat")}>⌕ <span>Ask DocMind</span></button><button className={view === "docs" ? "nav active" : "nav"} onClick={() => setView("docs")}>▤ <span>Documents</span><small>{docs.length}</small></button>{admin && <button className={view === "access" ? "nav active" : "nav"} onClick={() => setView("access")}>♙ <span>People & access</span></button>}</nav><div className="profile"><span className="avatar">{user.external_subject.slice(0, 1).toUpperCase()}</span><div><strong>{user.external_subject}</strong><small>{admin ? "Administrator" : "Member"}</small></div><button aria-label="Sign out" title="Sign out" onClick={logout}>↪</button></div></aside><div className="main-area"><header className="topbar"><span>Workspace <b>›</b> {view === "chat" ? "Ask" : view === "docs" ? "Documents" : "People & access"}</span><small>● Local workspace</small></header>{error && <div className="banner" role="alert">{error}<button aria-label="Dismiss error" onClick={() => setError("")}>×</button></div>}
    {view === "chat" && <main className="chat-page"><div className="chat-body">{messages.length === 0 ? <div className="welcome"><div className="hero-mark">✦</div><p className="eyebrow">DOCUMENT INTELLIGENCE</p><h1>Ask anything across<br /><em>your documents.</em></h1><p className="muted">Answers are grounded in the sources you can access. Open any citation to see the original passage.</p><div className="suggestions">{["Summarize the key policies", "What do the documents say about leave?", "Are there any conflicting requirements?"].map((q) => <button key={q} onClick={() => setQuestion(q)}>{q}<span>↗</span></button>)}</div></div> : <div className="thread">{messages.map((m, i) => <section className="exchange" key={i}><div className="question-bubble">{m.question}</div><div className="answer-block"><span className="answer-mark">D</span><div><p className="answer-label">DOCMIND</p><p className="answer-text">{m.answer || (m.pending ? "Searching your documents…" : "No answer returned.")}</p>{m.sources.length > 0 && <div className="sources"><small>SOURCES</small>{m.sources.map((s) => <button key={s.id} onClick={() => setSource(s)}><b>{s.id}</b><span>{s.filename}<small>{s.locator}</small></span>↗</button>)}</div>}</div></div></section>)}</div>}</div><form className="composer" onSubmit={ask}><label htmlFor="question" className="sr-only">Ask a question</label><input id="question" placeholder="Ask a question about your documents…" value={question} onChange={(e) => setQuestion(e.target.value)} maxLength={2000} /><button disabled={!question.trim() || asking} aria-label="Send question">↑</button><p>Answers use only documents shared with you. Verify important details in the source.</p></form></main>}
    {view === "docs" && <main className="content-page"><div className="page-heading"><div><p className="eyebrow">KNOWLEDGE BASE</p><h1>Documents</h1><p className="muted">Browse the files available to your account.</p></div>{admin && <label className="upload-button">＋ Upload document<input type="file" accept=".pdf,.docx,.txt" onChange={(e) => { upload(e.target.files?.[0]); e.target.value = ""; }} /></label>}</div><button className="refresh" onClick={refreshDocs}>Refresh documents</button><div className="document-list">{docs.length === 0 ? <p className="empty-list">No documents available yet.</p> : docs.map((d) => <button className="document-row" key={d.id} onClick={() => setSelected(d)}><span className="document-icon">▤</span><span className="document-name"><strong>{d.filename}</strong><small>{d.chunk_count} passages · {new Date(d.created_at).toLocaleDateString()}</small></span><span className={`badge ${d.status}`}>{d.status}</span><span>›</span></button>)}</div></main>}
    {view === "access" && admin && <main className="content-page"><div className="page-heading"><div><p className="eyebrow">ADMINISTRATION</p><h1>People & access</h1><p className="muted">Create local accounts and decide which roles can read each document.</p></div></div><div className="admin-grid"><section className="panel"><h2>Create account</h2><form onSubmit={createUser} className="stack-form"><label>Username<input value={newUser} onChange={(e) => setNewUser(e.target.value)} required minLength={3} /></label><label>Password<input type="password" value={newPassword} onChange={(e) => setNewPassword(e.target.value)} required minLength={12} placeholder="At least 12 characters" /></label><label>Role<select value={newRole} onChange={(e) => setNewRole(e.target.value)}>{roles.map((r) => <option key={r}>{r}</option>)}</select></label><button className="primary">Create account</button></form></section><section className="panel"><h2>Create role</h2><p className="muted">Use roles to share documents with groups.</p><form onSubmit={createRole} className="stack-form"><label>Role name<input value={roleName} onChange={(e) => setRoleName(e.target.value)} required placeholder="e.g. finance" /></label><button className="secondary">Create role</button></form><div className="role-list">{roles.map((r) => <span key={r}>{r}</span>)}</div></section></div><section className="panel user-panel"><h2>Accounts</h2>{users.map((u) => <div className="user-row" key={u.id}><span className="avatar">{u.external_subject.slice(0, 1).toUpperCase()}</span><strong>{u.external_subject}</strong><span>{u.roles.join(", ")}</span><select aria-label={`Add role to ${u.external_subject}`} defaultValue="" onChange={async (e) => { if (!e.target.value) return; try { await api(`/admin/users/${u.id}/roles/${e.target.value}`, { method: "POST" }); refreshAdmin(); e.target.value = ""; } catch (error) { setError((error as Error).message); } }}><option value="">Add role…</option>{roles.filter((r) => !u.roles.includes(r)).map((r) => <option key={r}>{r}</option>)}</select></div>)}</section></main>}
    </div>{(selected || source) && <div className="drawer-backdrop" onClick={() => { setSelected(null); setSource(null); }}><aside className="drawer" onClick={(e) => e.stopPropagation()} aria-label="Details"><button className="drawer-close" aria-label="Close details" onClick={() => { setSelected(null); setSource(null); }}>×</button>{source ? <><p className="eyebrow">SOURCE {source.id}</p><h2>{source.filename}</h2><p className="muted">{source.locator}</p><div className="passage">{source.highlighted_text}</div><button className="secondary" onClick={() => { setView("docs"); setSelected(docs.find((d) => d.id === source.document_id) || null); setSource(null); }}>View document</button></> : selected && <><p className="eyebrow">DOCUMENT DETAILS</p><h2>{selected.filename}</h2><span className={`badge ${selected.status}`}>{selected.status}</span><p className="muted">Added {new Date(selected.created_at).toLocaleDateString()} · {selected.chunk_count} passages</p>{selected.error && <p className="error">{selected.error}</p>}{selected.status === "failed" && admin && <button className="secondary" onClick={async () => { try { await api(`/documents/${selected.id}/retry`, { method: "POST" }); refreshDocs(); setSelected(null); } catch (e) { setError((e as Error).message); } }}>Retry processing</button>}<h3>Summary</h3><p>{selected.summary || "A summary will appear when processing finishes."}</p>{admin && <section className="grant-section"><h3>Who can read this?</h3><p className="muted">Administrators always have access.</p><div className="grant-form"><select aria-label="Role to grant" value={grantRole} onChange={(e) => setGrantRole(e.target.value)}>{roles.filter((r) => r !== "admin").map((r) => <option key={r}>{r}</option>)}</select><button className="secondary" onClick={() => grant(grantRole, "POST")}>Grant role</button></div><div className="role-list">{grants.map((r) => <span key={r}>{r}<button aria-label={`Revoke ${r}`} onClick={() => grant(r, "DELETE")}>×</button></span>)}</div></section>}<h3>Passages</h3>{chunks.map((c) => <div className="passage" key={c.ordinal}><small>{c.locator}</small><p>{c.content}</p></div>)}</>}</aside></div>}</div>;
}
