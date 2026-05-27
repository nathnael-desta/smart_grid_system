import React, { useEffect, useMemo, useState } from "react";
import { createRoot } from "react-dom/client";
import { Activity, Bell, Building2, Download, Lock, LogOut, MapPin, Search, Settings, Shield, SlidersHorizontal } from "lucide-react";
import { CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Circle, MapContainer, Marker, TileLayer, Tooltip as LeafletTooltip, useMapEvents } from "react-leaflet";
import "leaflet/dist/leaflet.css";
import "./styles.css";

const API = import.meta.env.VITE_API_BASE_URL || "http://localhost:8000";

type User = { id: number; email: string; role: "admin" | "company"; company_id: number | null; name: string };
type System = {
  id: string; name: string; status: string; health_score: number; location_lat: number; location_lng: number;
  company_name: string; area_name: string; latest_reading?: Reading;
};
type Reading = {
  timestamp: string; voltage: number; current: number; temperature: number; humidity: number; action: string;
  health_score: number; source: string; anomaly: number; reason: string;
};
type Detail = {
  system: System; readings: Reading[]; components: ComponentLoad[]; features: Record<string, number>;
  insights: Insight[]; incidents: Incident[]; notifications: NotificationLog[]; summary: RangeSummary; range: string; safety_limits: SafetyLimits;
};
type SafetyLimits = { voltage_min: number; voltage_max: number; current_max: number; temperature_max: number };
type RangeSummary = {
  readings_count: number; avg_voltage: number; avg_current: number; avg_temperature: number; avg_health: number;
  warning_count: number; critical_count: number; normal_count: number;
};
type ComponentLoad = { id: number; name: string; priority: number; critical: number; rated_kw: number; current_kw: number; state: string };
type Insight = { id: number; event_type: string; risk_score: number; summary: string; recommendation: string; source: string; action: string; timestamp: string };
type Incident = { id: number; severity: string; title: string; description: string; action: string; started_at: string };
type NotificationLog = { id: number; channel: string; recipient: string; message: string; status: string; timestamp: string };
type LatchInfo = { latched: boolean; action?: string; reason?: string; latched_at?: string };
type AreaSummary = { id: number; name: string; center_lat: number; center_lng: number; radius_km: number; systems_count: number; avg_voltage: number; avg_current: number; avg_health: number };
type DraftSystem = { system_id: string; name: string; latitude: number; longitude: number; area_id?: number };
type RangeKey = "last_10_minutes" | "daily" | "weekly" | "monthly" | "year_to_date";
const RANGE_OPTIONS: { key: RangeKey; label: string }[] = [
  { key: "last_10_minutes", label: "last ten minutes" },
  { key: "daily", label: "daily" },
  { key: "weekly", label: "weekly" },
  { key: "monthly", label: "monthly" },
  { key: "year_to_date", label: "year to date" },
];
const EMPTY_SUMMARY: RangeSummary = {
  readings_count: 0,
  avg_voltage: 0,
  avg_current: 0,
  avg_temperature: 0,
  avg_health: 0,
  warning_count: 0,
  critical_count: 0,
  normal_count: 0,
};

async function api<T>(path: string, token?: string, options: RequestInit = {}): Promise<T> {
  const res = await fetch(`${API}${path}`, {
    ...options,
    headers: { "Content-Type": "application/json", ...(token ? { Authorization: `Bearer ${token}` } : {}), ...(options.headers || {}) }
  });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

function fmt(n?: number, d = 1) { return typeof n === "number" ? n.toFixed(d) : "0.0"; }
function rangeLabel(range: string) { return RANGE_OPTIONS.find(option => option.key === range)?.label || range.split("_").join(" "); }
function statusClass(status: string) { return status === "CRITICAL" ? "critical" : status === "WARNING" ? "warning" : "normal"; }
function riskCopy(risk = 0) {
  if (risk >= 0.8) return { label: "Critical risk", text: "Immediate transformer stress is likely. Non-essential loads should stay disconnected.", tone: "critical" };
  if (risk >= 0.55) return { label: "Rising risk", text: "Demand or fluctuation is building. Watch for warning escalation.", tone: "warning" };
  return { label: "Stable risk", text: "Readings are within the expected operating envelope.", tone: "normal" };
}
function actionCopy(action = "NONE") {
  if (action === "SHED_ALL") return { title: "Critical shutdown", text: "Relay 1 and Relay 2 are OFF.", tone: "critical" };
  if (action === "SHED_P3") return { title: "Priority load shed", text: "Relay 1 is OFF. Relay 2 remains ON.", tone: "warning" };
  return { title: "Normal supply", text: "Relay 1 and Relay 2 are ON.", tone: "normal" };
}

function Login({ onLogin }: { onLogin: (token: string, user: User) => void }) {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [resetToken, setResetToken] = useState("");
  const [error, setError] = useState("");
  async function submit(e: React.FormEvent) {
    e.preventDefault();
    try {
      const data = await api<{ access_token: string; user: User }>("/auth/login", undefined, { method: "POST", body: JSON.stringify({ email, password }) });
      onLogin(data.access_token, data.user);
    } catch (err) { setError(String(err)); }
  }
  async function reset() {
    const data = await api<{ reset_token: string }>("/auth/password-reset/request", undefined, { method: "POST", body: JSON.stringify({ email }) });
    setResetToken(data.reset_token);
  }
  return <main className="login-shell">
    <section className="login-visual">
      <div>
        <Shield size={34} />
        <h1>Operations Console</h1>
        <p>Fleet telemetry, bounded decisions, outage risk, and customer-facing energy health in one operational workspace.</p>
      </div>
    </section>
    <form className="login-panel" onSubmit={submit}>
      <h2>Sign in</h2>
      <label>Email<input value={email} onChange={e => setEmail(e.target.value)} /></label>
      <label>Password<input value={password} onChange={e => setPassword(e.target.value)} type="password" /></label>
      <button><Lock size={17} /> Log in</button>
      <div className="demo-users">
        <button type="button" onClick={() => { setEmail("admin@elpa.local"); setPassword("admin123"); }}>Admin demo</button>
        <button type="button" onClick={() => { setEmail("client@client.local"); setPassword("client123"); }}>Client demo</button>
      </div>
      <button className="ghost" type="button" onClick={reset}>Password reset</button>
      {resetToken && <p className="hint">Reset token: {resetToken}</p>}
      {error && <p className="error">{error}</p>}
    </form>
  </main>;
}

function App() {
  const [token, setToken] = useState(localStorage.getItem("grid_token") || "");
  const [user, setUser] = useState<User | null>(null);
  const [systems, setSystems] = useState<System[]>([]);
  const [selected, setSelected] = useState("");
  const [detail, setDetail] = useState<Detail | null>(null);
  const [areas, setAreas] = useState<AreaSummary[]>([]);
  const [range, setRange] = useState<RangeKey>("daily");
  const [query, setQuery] = useState("");
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [latch, setLatch] = useState<LatchInfo | null>(null);

  useEffect(() => {
    if (!token) return;
    api<User>("/auth/me", token).then(setUser).catch(() => setToken(""));
  }, [token]);

  useEffect(() => {
    if (!token || !user) return;
    const load = () => {
      api<System[]>("/systems", token).then(rows => {
        setSystems(rows);
      });
      if (user.role === "admin") api<AreaSummary[]>(`/admin/areas?range=${range}`, token).then(setAreas);
    };
    load();
    const timer = setInterval(load, 5000);
    return () => clearInterval(timer);
  }, [token, user, range]);

  useEffect(() => {
    if (!token || !selected) { setDetail(null); return; }
    const loadDetail = () => api<Detail>(`/systems/${selected}?range=${range}`, token).then(setDetail);
    loadDetail();
    const timer = setInterval(loadDetail, 3000);
    return () => clearInterval(timer);
  }, [token, selected, range]);

  useEffect(() => {
    if (!selected) { setLatch(null); return; }
    const loadLatch = () => fetch(`${API}/systems/${selected}/latch`).then(r => r.json()).then((data: LatchInfo) => setLatch(data.latched ? data : null));
    loadLatch();
    const timer = setInterval(loadLatch, 3000);
    return () => clearInterval(timer);
  }, [selected]);

  async function resetSystem() {
    if (!selected) return;
    await api(`/systems/${selected}/reset`, token, { method: "POST" });
    setLatch(null);
  }

  if (!token || !user) return <Login onLogin={(t, u) => { localStorage.setItem("grid_token", t); setToken(t); setUser(u); }} />;

  const filtered = systems.filter(s => `${s.id} ${s.name} ${s.area_name}`.toLowerCase().includes(query.toLowerCase()));
  const latest = detail?.readings[detail.readings.length - 1];
  const summary = detail?.summary || EMPTY_SUMMARY;
  const totalKw = detail?.components.reduce((sum, c) => sum + c.current_kw, 0) || 0;
  const risk = detail?.insights[0]?.risk_score || 0;
  const riskInfo = riskCopy(risk);
  async function exportCsv() {
    const res = await fetch(`${API}/systems/${selected}/export.csv?range=${range}`, { headers: { Authorization: `Bearer ${token}` } });
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${selected}-${range}-readings.csv`;
    a.click();
    URL.revokeObjectURL(url);
  }
  async function saveSafetyLimits(limits: SafetyLimits) {
    if (!detail) return;
    const updated = await api<SafetyLimits>(`/systems/${detail.system.id}/safety-limits`, token, { method: "PATCH", body: JSON.stringify(limits) });
    setDetail({ ...detail, safety_limits: updated });
  }

  return <main className="app-shell">
    <aside>
      <div className="brand"><span>{user.role === "admin" ? "Admin Dashboard" : "Client Dashboard"}</span></div>
      <div className={`user-card ${settingsOpen ? "active" : ""}`} role="button" tabIndex={0} onClick={() => setSettingsOpen(true)} onKeyDown={e => { if (e.key === "Enter" || e.key === " ") setSettingsOpen(true); }}>
        <Building2 size={18} />
        <div><strong>{user.name}</strong><small>{user.role === "admin" ? "System admin" : "Client"}</small></div>
        <Settings size={16} className="user-card-action" />
      </div>
      <div className="search"><Search size={16} /><input placeholder="Find system by ID" value={query} onChange={e => setQuery(e.target.value)} /></div>
      <nav>{filtered.map(s => <button key={s.id} className={s.id === selected ? "active" : ""} onClick={() => { setSelected(s.id); setSettingsOpen(false); }}>
        <span>{s.id}</span><small>{s.name}</small><b className={statusClass(s.status)}>{s.status}</b>
      </button>)}</nav>
      {user.role === "admin" && <div className="sidebar-actions">
        <CreateCustomer token={token} areas={areas} onCreated={() => api<System[]>("/systems", token).then(setSystems)} />
      </div>}
      <button className="logout" onClick={() => { localStorage.removeItem("grid_token"); setToken(""); }}><LogOut size={16} /> Log out</button>
    </aside>
    <section className={`content ${!settingsOpen && !selected ? "map-mode" : ""}`}>
      {(settingsOpen || selected) && <header>
        <div><h1>{settingsOpen ? "Settings" : user.role === "admin" ? "Fleet Operations" : "Energy Health"}</h1><p>{settingsOpen ? "Account context and decision boundaries." : "Live readings merge with historic telemetry, external signals, and bounded insights."}</p></div>
        <div className="header-actions">
          {settingsOpen && <button className="ghost" onClick={() => setSettingsOpen(false)}><Activity size={16} /> Dashboard</button>}
          {!settingsOpen && selected && <button className="ghost" onClick={() => setSelected("")}><MapPin size={16} /> All systems</button>}
          {!settingsOpen && selected && <div className="segmented">{RANGE_OPTIONS.map(r => <button key={r.key} className={range === r.key ? "on" : ""} onClick={() => setRange(r.key)}>{r.label}</button>)}</div>}
        </div>
      </header>}
      {settingsOpen && <SettingsSection user={user} detail={detail} onSaveSafetyLimits={saveSafetyLimits} />}
      {!settingsOpen && !selected && <section className="admin-map-first">
        <Map systems={filtered} areas={user.role === "admin" ? areas : []} onSelect={setSelected} />
      </section>}
      {!settingsOpen && selected && !detail && <section className="loading-state">Loading selected system...</section>}
      {!settingsOpen && selected && detail && <><section>
        <Panel title="Telemetry trends" icon={<Activity size={18} />}>
          <Trends readings={detail?.readings || []} range={range} />
        </Panel>
      </section>
      <section className="metric-grid">
        <Metric title={`${rangeLabel(range)} health`} value={`${fmt(summary.avg_health, 0)}`} caption={`Latest system score: ${detail.system.health_score ?? 0}`} tone={statusClass(detail.system.status || "NORMAL")} />
        <Metric title={`${rangeLabel(range)} avg voltage`} value={`${fmt(summary.avg_voltage)} V`} caption={`Latest: ${fmt(latest?.voltage)} V`} />
        <Metric title={`${rangeLabel(range)} avg current`} value={`${fmt(summary.avg_current)} A`} caption={`Latest: ${fmt(latest?.current)} A`} />
        <Metric title={riskInfo.label} value={`${Math.round(risk * 100)}%`} caption={riskInfo.text} tone={riskInfo.tone} />
      </section>
      <DecisionPanel detail={detail} latch={latch} onReset={resetSystem} />
      <RangeSummaryPanel summary={summary} range={range} />
      <section className="main-grid lower">
        <Panel title="System detail" action={<button className="download" onClick={exportCsv}><Download size={16} /> CSV</button>}>
          <SystemDetail detail={detail} totalKw={totalKw} />
        </Panel>
        <Panel title="AI recommendations and notifications" icon={<Bell size={18} />}>
          <AgentPanel detail={detail} />
        </Panel>
      </section>
      {user.role === "admin" && <Panel title="Area-wide telemetry"><AreaTable rows={areas} /></Panel>}</>}
    </section>
  </main>;
}

function Metric({ title, value, caption, tone = "" }: { title: string; value: string; caption?: string; tone?: string }) {
  return <div className={`metric ${tone}`}><span>{title}</span><strong>{value}</strong>{caption && <small>{caption}</small>}</div>;
}
function Panel({ title, icon, action, children }: { title: string; icon?: React.ReactNode; action?: React.ReactNode; children: React.ReactNode }) {
  return <section className="panel"><div className="panel-title"><div>{icon}{title}</div>{action}</div>{children}</section>;
}
function SettingsSection({ user, detail, onSaveSafetyLimits }: { user: User; detail: Detail | null; onSaveSafetyLimits: (limits: SafetyLimits) => Promise<void> }) {
  return <section className="settings-grid">
    <Panel title="Profile" icon={<Settings size={18} />}>
      <div className="settings-list">
        <div><span>Name</span><strong>{user.name}</strong></div>
        <div><span>Email</span><strong>{user.email}</strong></div>
        <div><span>Access</span><strong>{user.role === "admin" ? "System admin" : "Client"}</strong></div>
      </div>
    </Panel>
    {user.role === "admin" && (detail ? <SafetyLimitsPanel systemId={detail.system.id} limits={detail.safety_limits} onSave={onSaveSafetyLimits} /> : <Panel title="Safety limits" icon={<SlidersHorizontal size={18} />}>
      <p className="settings-empty">Select a system to edit its decision boundaries.</p>
    </Panel>)}
  </section>;
}
function Map({ systems, areas, onSelect }: { systems: System[]; areas: AreaSummary[]; onSelect: (id: string) => void }) {
  const center = systems[0] ? [systems[0].location_lat, systems[0].location_lng] as [number, number] : [9.03, 38.76] as [number, number];
  return <MapContainer center={center} zoom={11} scrollWheelZoom={false} className="map">
    <TileLayer attribution="&copy; OpenStreetMap" url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png" />
    {areas.map(a => <Circle key={a.id} center={[a.center_lat, a.center_lng]} radius={a.radius_km * 1000} pathOptions={{ color: "#2563eb", fillOpacity: 0.05 }} />)}
    {systems.map(s => <Marker key={s.id} position={[s.location_lat, s.location_lng]} eventHandlers={{ click: () => onSelect(s.id) }}>
      <LeafletTooltip direction="top" offset={[0, -12]} opacity={1}><strong>{s.id}</strong><br />{s.name}<br />Click to open</LeafletTooltip>
    </Marker>)}
  </MapContainer>;
}
function CreateCustomer({ token, areas, onCreated }: { token: string; areas: AreaSummary[]; onCreated: () => void }) {
  const [open, setOpen] = useState(false);
  const [accountName, setAccountName] = useState("");
  const [contactName, setContactName] = useState("");
  const [phone, setPhone] = useState("");
  const [email, setEmail] = useState("");
  const [systems, setSystems] = useState<DraftSystem[]>([{ system_id: `SYS-${Date.now().toString().slice(-5)}`, name: "New monitored system", latitude: 9.03, longitude: 38.76 }]);
  async function submit(e: React.FormEvent) {
    e.preventDefault();
    await api("/admin/customers", token, { method: "POST", body: JSON.stringify({ account_name: accountName, contact_name: contactName, phone, email, password: "client123", systems }) });
    setOpen(false);
    setAccountName(""); setContactName(""); setPhone(""); setEmail("");
    onCreated();
  }
  if (!open) return <button onClick={() => setOpen(true)}>New customer</button>;
  return <div className="modal-backdrop">
    <form className="customer-modal" onSubmit={submit}>
      <div className="modal-head"><h2>Create customer account</h2><button type="button" className="ghost" onClick={() => setOpen(false)}>Close</button></div>
      <div className="form-grid">
        <label>Account name<input required value={accountName} onChange={e => setAccountName(e.target.value)} /></label>
        <label>Phone number<input required value={phone} onChange={e => setPhone(e.target.value)} /></label>
        <label>Alert email<input required type="email" value={email} onChange={e => setEmail(e.target.value)} /></label>
        <label>Contact name<input required value={contactName} onChange={e => setContactName(e.target.value)} /></label>
      </div>
      <div className="system-editor">
        <h3>Systems</h3>
        {systems.map((sys, index) => <div className="system-draft" key={index}>
          <label>System ID<input value={sys.system_id} onChange={e => setSystems(updateDraft(systems, index, { system_id: e.target.value }))} /></label>
          <label>Name<input value={sys.name} onChange={e => setSystems(updateDraft(systems, index, { name: e.target.value }))} /></label>
          <label>Latitude<input type="number" step="0.000001" value={sys.latitude} onChange={e => setSystems(updateDraft(systems, index, { latitude: Number(e.target.value) }))} /></label>
          <label>Longitude<input type="number" step="0.000001" value={sys.longitude} onChange={e => setSystems(updateDraft(systems, index, { longitude: Number(e.target.value) }))} /></label>
          <label>Area<select value={sys.area_id || ""} onChange={e => setSystems(updateDraft(systems, index, { area_id: e.target.value ? Number(e.target.value) : undefined }))}><option value="">Default area</option>{areas.map(a => <option key={a.id} value={a.id}>{a.name}</option>)}</select></label>
          <div className="picker-map"><LocationPicker value={sys} onChange={next => setSystems(updateDraft(systems, index, next))} /></div>
        </div>)}
        <button type="button" className="ghost" onClick={() => setSystems([...systems, { system_id: `SYS-${Date.now().toString().slice(-5)}`, name: "Additional system", latitude: 9.03, longitude: 38.76 }])}>Add another system</button>
      </div>
      <button>Create account and systems</button>
    </form>
  </div>;
}
function updateDraft(systems: DraftSystem[], index: number, patch: Partial<DraftSystem>) {
  return systems.map((item, i) => i === index ? { ...item, ...patch } : item);
}
function LocationPicker({ value, onChange }: { value: DraftSystem; onChange: (patch: Partial<DraftSystem>) => void }) {
  function ClickCapture() {
    useMapEvents({ click: e => onChange({ latitude: Number(e.latlng.lat.toFixed(6)), longitude: Number(e.latlng.lng.toFixed(6)) }) });
    return null;
  }
  return <MapContainer center={[value.latitude, value.longitude]} zoom={12} scrollWheelZoom className="mini-map">
    <TileLayer attribution="&copy; OpenStreetMap" url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png" />
    <ClickCapture />
    <Marker position={[value.latitude, value.longitude]} />
  </MapContainer>;
}
function sampleReadings(readings: Reading[], maxPoints = 160) {
  if (readings.length <= maxPoints) return readings;
  const step = Math.ceil(readings.length / maxPoints);
  const sampled = readings.filter((_, index) => index % step === 0);
  const latest = readings[readings.length - 1];
  return sampled[sampled.length - 1] === latest ? sampled : [...sampled, latest];
}
function chartTimeLabel(timestamp: string, range: RangeKey) {
  const date = new Date(timestamp);
  if (range === "weekly" || range === "monthly") return date.toLocaleString([], { month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" });
  if (range === "year_to_date") return date.toLocaleDateString([], { month: "short", day: "numeric" });
  return date.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
}
function Trends({ readings, range }: { readings: Reading[]; range: RangeKey }) {
  const data = useMemo(() => sampleReadings(readings, range === "last_10_minutes" ? readings.length : 160).map(r => ({
    ...r,
    power_kw: Number(((r.voltage * r.current) / 1000).toFixed(2)),
    time: chartTimeLabel(r.timestamp, range)
  })), [readings, range]);
  return <div className="trend-wrap">
    <div className="stage-strip">{data.map((r, index) => <span key={`${r.timestamp}-${index}`} className={`stage ${r.action === "SHED_ALL" ? "critical-bg" : r.action === "SHED_P3" ? "warning-bg" : "normal-bg"}`} title={`${r.time}: ${r.action}`} />)}</div>
    <ResponsiveContainer height={300}><LineChart data={data}><CartesianGrid strokeDasharray="3 3" /><XAxis dataKey="time" minTickGap={28} /><YAxis /><Tooltip content={<StageTooltip />} /><Legend /><Line dataKey="voltage" name="Voltage (V)" stroke="#2563eb" dot={false} /><Line dataKey="current" name="Current (A)" stroke="#dc2626" dot={false} /><Line dataKey="temperature" name="Temperature (C)" stroke="#f59e0b" dot={false} /><Line dataKey="power_kw" name="Power (kW)" stroke="#059669" dot={false} strokeWidth={2} /></LineChart></ResponsiveContainer>
    <div className="stage-legend"><span><i className="normal-bg" />Normal</span><span><i className="warning-bg" />Warning / Relay 1 off</span><span><i className="critical-bg" />Critical / both off</span></div>
  </div>;
}
function StageTooltip({ active, payload, label }: any) {
  if (!active || !payload?.length) return null;
  const row = payload[0].payload as Reading & { time: string; power_kw: number };
  const action = actionCopy(row.action);
  return <div className="chart-tooltip">
    <b>{label}</b><strong className={action.tone}>{action.title}</strong>
    <span>Voltage: {fmt(row.voltage)} V</span><span>Current: {fmt(row.current)} A</span><span>Temperature: {fmt(row.temperature)} C</span>
    <span>Calculated power: {fmt(row.power_kw, 2)} kW</span>
    {row.reason && <small>{row.reason}</small>}
  </div>;
}
function DecisionPanel({ detail, latch, onReset }: { detail: Detail | null; latch: LatchInfo | null; onReset: () => void }) {
  const latest = detail?.readings[detail.readings.length - 1];
  const action = actionCopy(latest?.action);
  return <section className={`decision-panel ${action.tone}`}>
    <div><span>Safety governor decision</span><strong>{action.title}</strong><p>{action.text}</p></div>
    {latch && <div className="latch-banner">
      <div><strong>System latched</strong><p>{latch.reason}</p><p>Relays will stay off until you manually reset the system.</p></div>
      <button className="reset-btn" onClick={onReset}>Reset System</button>
    </div>}
    <div className="relay-grid">
      {(detail?.components || []).map(c => <div key={c.id} className={`relay-tile ${c.state === "ON" ? "on" : "off"}`}><small>Relay {c.priority === 3 ? "1" : "2"}</small><b>{c.name.replace("Priority 3 ", "").replace("Priority 2 ", "")}</b><span>{c.state}</span></div>)}
    </div>
  </section>;
}
function SafetyLimitsPanel({ systemId, limits, onSave }: { systemId: string; limits: SafetyLimits; onSave: (limits: SafetyLimits) => Promise<void> }) {
  const [draft, setDraft] = useState<SafetyLimits>(limits);
  const [dirty, setDirty] = useState(false);
  const [status, setStatus] = useState("");
  useEffect(() => { setDraft(limits); setDirty(false); setStatus(""); }, [systemId]);
  useEffect(() => { if (!dirty) setDraft(limits); }, [limits.voltage_min, limits.voltage_max, limits.current_max, limits.temperature_max, dirty]);
  function setField(key: keyof SafetyLimits, value: string) {
    setDraft({ ...draft, [key]: Number(value) });
    setDirty(true);
    setStatus("");
  }
  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setStatus("Saving...");
    try {
      await onSave(draft);
      setDirty(false);
      setStatus("Saved");
    } catch (err) {
      setStatus(String(err));
    }
  }
  return <section className="limits-panel">
    <div className="limits-copy">
      <div><SlidersHorizontal size={18} /><span>Safety limits</span></div>
      <strong>Normal, warning, and shed boundaries</strong>
      <p>Normal stays within all limits. Any exceeded limit sheds Relay 1. Current and temperature exceeded together shed both relays.</p>
    </div>
    <form className="limits-form" onSubmit={submit}>
      <label>Min voltage<input type="number" step="0.1" value={draft.voltage_min} onChange={e => setField("voltage_min", e.target.value)} /></label>
      <label>Max voltage<input type="number" step="0.1" value={draft.voltage_max} onChange={e => setField("voltage_max", e.target.value)} /></label>
      <label>Max current<input type="number" step="0.1" value={draft.current_max} onChange={e => setField("current_max", e.target.value)} /></label>
      <label>Max temp<input type="number" step="0.1" value={draft.temperature_max} onChange={e => setField("temperature_max", e.target.value)} /></label>
      <div className="limits-actions"><button>Save limits</button>{status && <small>{status}</small>}</div>
    </form>
  </section>;
}
function RangeSummaryPanel({ summary, range }: { summary?: RangeSummary; range: string }) {
  const total = summary?.readings_count || 0;
  const normal = summary?.normal_count || 0;
  const warning = summary?.warning_count || 0;
  const critical = summary?.critical_count || 0;
  return <section className="range-summary">
    <div><span>Current range</span><strong>{rangeLabel(range)}</strong><small>{total} readings in this view</small></div>
    <div className="range-bars">
      <RangeBar label="Normal" value={normal} total={total} className="normal-bg" />
      <RangeBar label="Warning" value={warning} total={total} className="warning-bg" />
      <RangeBar label="Critical" value={critical} total={total} className="critical-bg" />
    </div>
  </section>;
}
function RangeBar({ label, value, total, className }: { label: string; value: number; total: number; className: string }) {
  const width = total ? Math.max(3, Math.round((value / total) * 100)) : 0;
  return <div className="range-bar-row"><span>{label}</span><div><i className={className} style={{ width: `${width}%` }} /></div><b>{value}</b></div>;
}
function SystemDetail({ detail, totalKw }: { detail: Detail | null; totalKw: number }) {
  if (!detail) return <p>Loading system...</p>;
  return <div className="detail-list">
    <div><strong>{detail.system.id}</strong><span>{detail.system.name} · {detail.system.area_name}</span></div>
    <div className="component-bars">{detail.components.map(c => <div key={c.id}><span>{c.name}</span><b>{c.state} · {fmt(c.current_kw)} / {fmt(c.rated_kw)} kW</b><meter min={0} max={c.rated_kw} value={c.current_kw} /></div>)}</div>
    <p>Total active load: <strong>{fmt(totalKw)} kW</strong></p>
    <p>Fluctuation: {fmt(detail.features.voltage_fluctuation, 2)} · Ramp: {fmt(detail.features.current_ramp_rate, 2)}A · Predicted current: {fmt(detail.features.predicted_current_60s)}A</p>
  </div>;
}
function AgentPanel({ detail }: { detail: Detail | null }) {
  const insight = detail?.insights[0];
  const info = riskCopy(insight?.risk_score || 0);
  return <div className="agent-panel redesigned">
    {insight ? <div className={`ai-card ${info.tone}`}>
      <div className="ai-card-top"><span>{info.label}</span><b>{Math.round(insight.risk_score * 100)}%</b></div>
      <h3>{insight.event_type.split("_").join(" ")}</h3>
      <p>{insight.summary}</p>
      <div className="recommendation"><strong>Recommendation</strong><span>{insight.recommendation}</span></div>
      <small>Source: {insight.source} · Safety action: {insight.action}</small>
    </div> : <p>No AI insight yet.</p>}
    <div className="notification-card">
      <h3>Notifications</h3>
      {(detail?.notifications || []).slice(0, 5).map(n => <div className="notification" key={n.id}><b>{n.channel.replace("_", " ")}</b><span>{n.message}</span><small>{n.status}</small></div>)}
      {!(detail?.notifications || []).length && <p>No notifications triggered.</p>}
    </div>
  </div>;
}
function AreaTable({ rows }: { rows: AreaSummary[] }) {
  return <table><thead><tr><th>Area</th><th>Systems</th><th>Avg V</th><th>Avg I</th><th>Health</th></tr></thead><tbody>{rows.map(r => <tr key={r.id}><td>{r.name}</td><td>{r.systems_count}</td><td>{fmt(r.avg_voltage)}</td><td>{fmt(r.avg_current)}</td><td>{fmt(r.avg_health, 0)}</td></tr>)}</tbody></table>;
}

createRoot(document.getElementById("root")!).render(<App />);
