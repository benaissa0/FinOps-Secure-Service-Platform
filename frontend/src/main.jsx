import React, { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import "./styles.css";

const API = import.meta.env.VITE_API_URL || "http://127.0.0.1:8000";
const operatorToken = import.meta.env.VITE_OPERATOR_TOKEN || "operator-demo-token";

async function api(path, options = {}) {
  const response = await fetch(`${API}${path}`, {
    ...options,
    headers: { "Content-Type": "application/json", ...(options.headers || {}) },
  });
  const data = await response.json();
  if (!response.ok) throw new Error(data.detail?.error?.message || data.detail || "API error");
  return data;
}

function App() {
  const [session, setSession] = useState(null);
  const [message, setMessage] = useState("");
  const [messages, setMessages] = useState([]);
  const [status, setStatus] = useState("INQUIRY");
  const [health, setHealth] = useState(null);
  const [flux, setFlux] = useState({ alerts: [], targets: [], restricted_mode: false });
  const [error, setError] = useState("");

  async function refresh() {
    try {
      const [nextHealth, nextFlux] = await Promise.all([
        api("/api/health"),
        api("/api/security/flux", { headers: { Authorization: `Bearer ${operatorToken}` } }),
      ]);
      setHealth(nextHealth);
      setFlux(nextFlux);
    } catch (caught) {
      setError(caught.message);
    }
  }

  useEffect(() => { refresh(); const timer = setInterval(refresh, 5000); return () => clearInterval(timer); }, []);

  async function start() {
    try {
      const next = await api("/api/sessions", { method: "POST", body: JSON.stringify({ consent: true, channel: "chat", locale: "fr" }) });
      setSession(next);
      setMessages([{ role: "assistant", text: next.disclaimer_fr }]);
      setError("");
    } catch (caught) { setError(caught.message); }
  }

  async function send(event) {
    event.preventDefault();
    if (!session || !message.trim()) return;
    const text = message;
    setMessage("");
    setMessages((items) => [...items, { role: "user", text }]);
    try {
      const result = await api(`/api/sessions/${session.session_id}/messages`, {
        method: "POST",
        headers: { Authorization: `Bearer ${session.session_token}` },
        body: JSON.stringify({ text }),
      });
      setMessages((items) => [...items, { role: "assistant", text: result.reply }]);
      if (result.loan_status) setStatus(result.loan_status);
    } catch (caught) { setError(caught.message); }
  }

  return <main>
    <header><div><span className="eyebrow">FinGET / autonomous finance</span><h1>Clarity before credit.</h1><p>Conversation, deterministic eligibility, human approval, and a live security perimeter.</p></div><div className={`health ${health?.status === "ok" ? "ok" : "warn"}`}>{health ? `${health.status} / ${health.components?.llm_mode || "local"}` : "connecting"}</div></header>
    <section className="layout">
      <article className="panel advisor"><span className="eyebrow">Advisor</span><h2>Start a protected simulation</h2><p className="muted">The advisor and customer-intelligence roles may use OpenRouter. Eligibility, fraud, payment, and strategy stay local.</p><div className="chat">{messages.length ? messages.map((item, index) => <div className={`bubble ${item.role}`} key={`${item.role}-${index}`}>{item.text}</div>) : <div className="empty">Consent is required before conversation.</div>}</div>{!session ? <button onClick={start}>Give consent & start</button> : <form onSubmit={send}><input value={message} onChange={(event) => setMessage(event.target.value)} placeholder="Ex: 2 000 TND sur 12 mois" /><button type="submit">Send</button></form>}<div className="status">Status: <strong>{status}</strong></div></article>
      <aside className="panel security"><span className="eyebrow">Concoction agent</span><h2>Security perimeter</h2><div className={`risk ${flux.restricted_mode ? "danger" : "safe"}`}>{flux.restricted_mode ? "RESTRICTED MODE" : "MONITORING"}</div><div className="metrics"><div><b>{flux.targets?.length || 0}</b><span>targets</span></div><div><b>{flux.alerts?.length || 0}</b><span>alerts</span></div><div><b>{health?.components?.standby_agent ? "ON" : "OFF"}</b><span>standby</span></div></div><h3>Recent alerts</h3>{flux.alerts?.length ? flux.alerts.slice(-5).reverse().map((alert) => <div className="alert" key={alert.alert_id || `${alert.detector}-${alert.ts}`}><strong>{alert.severity}</strong><span>{alert.detector}</span><small>{alert.reason || "Security finding"}</small></div>) : <div className="empty">No alerts observed.</div>}</aside>
    </section>
    {error && <div className="error">{error}</div>}
    <footer>Simulation only. No real credit, payment, or financial decision.</footer>
  </main>;
}

createRoot(document.getElementById("root")).render(<App />);
