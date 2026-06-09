import { useState, useEffect, useRef, useCallback } from "react";

const API  = "http://localhost:6676";
const WS   = "ws://localhost:6676/ws";

// ── palette ──────────────────────────────────────────────────────────────────
const C = {
  bg:       "#08090c",
  surface:  "#0f1117",
  card:     "#13161e",
  border:   "#1c2030",
  borderHi: "#252a38",
  text:     "#dde2f0",
  muted:    "#5a6278",
  accent:   "#4f7cff",
  green:    "#22c55e",
  greenDim: "#0d2e1a",
  red:      "#ef4444",
  redDim:   "#2a0d0d",
  amber:    "#f59e0b",
  amberDim: "#2d1f00",
  blue:     "#3b82f6",
  blueDim:  "#0d1f3c",
  purple:   "#a855f7",
  purpleDim:"#1e0f30",
};

// ── state config ─────────────────────────────────────────────────────────────
const STATE_CFG = {
  NORMAL:         { label: "NORMAL",          color: C.muted,  bg: C.surface,    icon: "○" },
  UNDER_OCCUPIED: { label: "UNDER-OCCUPIED",  color: C.amber,  bg: C.amberDim,   icon: "⚠" },
  SECURE:         { label: "SECURE",          color: C.green,  bg: C.greenDim,   icon: "✓" },
  OVER_OCCUPIED:  { label: "OVER-OCCUPIED",   color: C.purple, bg: C.purpleDim,  icon: "!" },
  TAILGATING:     { label: "TAILGATING",      color: C.red,    bg: C.redDim,     icon: "⚡" },
};

const evtColor = (ev = "") => {
  if (ev.includes("TAILGATING") || ev.includes("VIOLATION")) return C.red;
  if (ev.includes("AUTH_ENTRY"))   return C.green;
  if (ev.includes("DROP"))         return C.amber;
  if (ev.includes("UNDER"))        return C.amber;
  if (ev.includes("OVER"))         return C.purple;
  if (ev.includes("SECURE"))       return C.green;
  if (ev.includes("RESET"))        return C.muted;
  return C.accent;
};

const fmt = ts => new Date(ts * 1000).toLocaleTimeString("en-IN", { hour12: false });

// ── tiny components ───────────────────────────────────────────────────────────
function Input({ label, value, onChange, placeholder }) {
  return (
    <label style={{ display:"flex", flexDirection:"column", gap:5 }}>
      <span style={{ fontSize:11, color:C.muted, letterSpacing:"0.08em", textTransform:"uppercase" }}>{label}</span>
      <input value={value} onChange={e => onChange(e.target.value)} placeholder={placeholder}
        style={{ background:C.bg, border:`1px solid ${C.borderHi}`, borderRadius:7,
          padding:"8px 11px", color:C.text, fontSize:13, outline:"none", width:"100%", boxSizing:"border-box" }} />
    </label>
  );
}

function Btn({ children, onClick, variant="primary", disabled, small }) {
  const V = { primary:{bg:C.accent,tc:"#fff"}, danger:{bg:C.red,tc:"#fff"},
              ghost:{bg:"transparent",tc:C.muted,border:C.borderHi}, success:{bg:C.green,tc:"#fff"} };
  const v = V[variant]||V.primary;
  return (
    <button onClick={onClick} disabled={disabled} style={{
      background:v.bg, color:v.tc, border:`1px solid ${v.border||v.bg}`,
      borderRadius:7, padding: small?"5px 12px":"8px 16px",
      fontSize: small?11:13, fontWeight:600, cursor:disabled?"not-allowed":"pointer",
      opacity:disabled?0.45:1, whiteSpace:"nowrap" }}>
      {children}
    </button>
  );
}

function Badge({ label, color, bg }) {
  return <span style={{ fontSize:10, fontWeight:700, letterSpacing:"0.1em",
    color, background:bg||color+"22", padding:"2px 8px", borderRadius:20, textTransform:"uppercase" }}>{label}</span>;
}

// ── tabs ──────────────────────────────────────────────────────────────────────
const TABS = ["Dashboard","Cameras","Enrollment","Audit Log"];

// ── APP ───────────────────────────────────────────────────────────────────────
export default function App() {
  const [tab, setTab]   = useState("Dashboard");
  const [data, setData] = useState(null);
  const [wsOk, setWsOk] = useState(false);
  const wsRef = useRef(null);

  const connect = useCallback(() => {
    const ws = new WebSocket(WS);
    wsRef.current = ws;
    ws.onopen    = () => setWsOk(true);
    ws.onclose   = () => { setWsOk(false); setTimeout(connect, 2500); };
    ws.onerror   = () => {};
    ws.onmessage = e => { try { setData(JSON.parse(e.data)); } catch {} };
  }, []);

  useEffect(() => { connect(); return () => wsRef.current?.close(); }, [connect]);
  useEffect(() => {
    const id = setInterval(() => { if (wsRef.current?.readyState===1) wsRef.current.send("ping"); }, 20000);
    return () => clearInterval(id);
  }, []);

  const st     = data?.alert_state ?? "NORMAL";
  const cfg    = STATE_CFG[st] || STATE_CFG.NORMAL;
  const isAlert = st === "TAILGATING" || st === "OVER_OCCUPIED";

  return (
    <div style={{ minHeight:"100vh", background:C.bg, color:C.text,
      fontFamily:"'DM Mono','Fira Code','Courier New',monospace", fontSize:13 }}>

      {/* alert banner */}
      {isAlert && (
        <div style={{ background:cfg.color, color:"#fff", textAlign:"center",
          padding:"9px", fontSize:13, fontWeight:700, letterSpacing:"0.15em",
          animation:"blink 1s ease-in-out infinite" }}>
          {cfg.icon} {cfg.label} DETECTED — SECURITY ALERT
        </div>
      )}

      {/* topbar */}
      <div style={{ display:"flex", alignItems:"center", justifyContent:"space-between",
        padding:"0 28px", height:52, borderBottom:`1px solid ${C.border}`, background:C.surface }}>
        <div style={{ display:"flex", alignItems:"center", gap:10 }}>
          <div style={{ width:26,height:26,borderRadius:6,background:isAlert?C.red:C.accent,
            display:"flex",alignItems:"center",justifyContent:"center",fontSize:13,
            transition:"background .3s" }}>◈</div>
          <span style={{ fontWeight:700, fontSize:14, letterSpacing:"0.1em" }}>SECURECAM</span>
        </div>

        <div style={{ display:"flex", gap:2 }}>
          {TABS.map(t => (
            <button key={t} onClick={() => setTab(t)} style={{
              background: tab===t ? "#1a2040":"transparent",
              color: tab===t ? C.accent : C.muted,
              border:"none", borderRadius:6, padding:"5px 14px",
              fontSize:12, fontWeight: tab===t?600:400, cursor:"pointer", letterSpacing:"0.04em" }}>
              {t}
            </button>
          ))}
        </div>

        <div style={{ display:"flex", alignItems:"center", gap:7, fontSize:11 }}>
          <div style={{ width:7,height:7,borderRadius:"50%",
            background:wsOk?C.green:C.red, transition:"background .3s" }}/>
          <span style={{ color:C.muted }}>{wsOk?"live":"offline"}</span>
        </div>
      </div>

      {/* content */}
      <div style={{ padding:"24px 28px", maxWidth:1120, margin:"0 auto" }}>
        {tab==="Dashboard"  && <Dashboard data={data} cfg={cfg} st={st} isAlert={isAlert} />}
        {tab==="Cameras"    && <Cameras />}
        {tab==="Enrollment" && <Enrollment />}
        {tab==="Audit Log"  && <AuditLog />}
      </div>

      <style>{`
        *{box-sizing:border-box;margin:0;padding:0}
        @keyframes blink{0%,100%{opacity:1}50%{opacity:.65}}
        input::placeholder{color:#2a2f3e}
        ::-webkit-scrollbar{width:5px}
        ::-webkit-scrollbar-track{background:transparent}
        ::-webkit-scrollbar-thumb{background:#202535;border-radius:3px}
      `}</style>
    </div>
  );
}

// ── Dashboard ─────────────────────────────────────────────────────────────────
function Dashboard({ data, cfg, st, isAlert }) {
  const occ  = data?.occupancy_count  ?? "—";
  const exp  = data?.expected_count   ?? "—";
  const drop = data?.drop_pending;
  const secs = data?.drop_seconds_remaining ?? 0;

  const reset = async () => {
    if (!confirm("Reset all counts?")) return;
    await fetch(`${API}/admin/reset`, { method:"POST" });
  };

  return (
    <div style={{ display:"flex", flexDirection:"column", gap:20 }}>

      {/* state banner */}
      <div style={{ display:"flex", alignItems:"center", justifyContent:"space-between",
        background:cfg.bg, border:`1px solid ${cfg.color}44`, borderRadius:12, padding:"18px 24px" }}>
        <div style={{ display:"flex", alignItems:"center", gap:14 }}>
          <span style={{ fontSize:28, lineHeight:1 }}>{cfg.icon}</span>
          <div>
            <div style={{ fontSize:20, fontWeight:700, color:cfg.color, letterSpacing:"0.05em" }}>
              {cfg.label}
            </div>
            <div style={{ fontSize:11, color:C.muted, marginTop:3 }}>
              {data ? fmt(data.timestamp) : "waiting…"}
              {drop && ` · drop pending — ${secs}s remaining`}
            </div>
          </div>
        </div>
        <Btn variant="ghost" small onClick={reset}>Reset</Btn>
      </div>

      {/* counters */}
      <div style={{ display:"grid", gridTemplateColumns:"1fr 1fr 1fr", gap:14 }}>
        {[
          { label:"Occupancy", sub:"cam2 · room count", val:occ,
            color: occ > 2 ? C.red : occ === 2 ? C.green : C.amber },
          { label:"Expected", sub:"cam1 · authenticated", val:exp,
            color: exp > 2 ? C.purple : exp === 2 ? C.green : C.amber },
          { label:"Delta", sub: typeof occ==="number"&&typeof exp==="number"
              ? (occ-exp>0?"over-occupied":occ-exp<0?"under-expected":"balanced") : "",
            val: typeof occ==="number"&&typeof exp==="number"
              ? (occ-exp>0?`+${occ-exp}`:occ-exp) : "—",
            color: typeof occ==="number"&&typeof exp==="number"
              ? (occ>exp?C.red:occ<exp?C.amber:C.green) : C.muted },
        ].map(({ label, sub, val, color }) => (
          <div key={label} style={{ background:C.card, border:`1px solid ${C.border}`,
            borderRadius:11, padding:"18px 22px" }}>
            <div style={{ fontSize:10, color:C.muted, letterSpacing:"0.1em", textTransform:"uppercase", marginBottom:6 }}>
              {label}
            </div>
            <div style={{ fontSize:42, fontWeight:700, color, lineHeight:1.1, fontVariantNumeric:"tabular-nums" }}>
              {val}
            </div>
            <div style={{ fontSize:11, color:C.muted, marginTop:4 }}>{sub}</div>
          </div>
        ))}
      </div>

      {/* drop timer bar */}
      {drop && (
        <div style={{ background:C.card, border:`1px solid ${C.amberDim}`, borderRadius:10, padding:"14px 18px" }}>
          <div style={{ display:"flex", justifyContent:"space-between", marginBottom:8, fontSize:12 }}>
            <span style={{ color:C.amber }}>⏳ Drop window active</span>
            <span style={{ color:C.muted }}>{secs}s remaining of 30s</span>
          </div>
          <div style={{ height:4, background:C.border, borderRadius:2 }}>
            <div style={{ height:"100%", width:`${(secs/30)*100}%`,
              background:C.amber, borderRadius:2, transition:"width .5s linear" }} />
          </div>
          <div style={{ fontSize:11, color:C.muted, marginTop:6 }}>
            Counts will decrement when window expires · rises cancel the window
          </div>
        </div>
      )}

      {/* state guide */}
      <div style={{ background:C.card, border:`1px solid ${C.border}`, borderRadius:11, overflow:"hidden" }}>
        <div style={{ padding:"11px 18px", borderBottom:`1px solid ${C.border}`,
          fontSize:10, color:C.muted, letterSpacing:"0.12em" }}>STATE GUIDE</div>
        <div style={{ display:"grid", gridTemplateColumns:"repeat(5,1fr)" }}>
          {Object.entries(STATE_CFG).map(([key, v]) => (
            <div key={key} style={{ padding:"12px 14px",
              background: st===key ? v.bg : "transparent",
              borderRight:`1px solid ${C.border}` }}>
              <div style={{ fontSize:16, marginBottom:4 }}>{v.icon}</div>
              <div style={{ fontSize:11, fontWeight:700, color:v.color }}>{v.label}</div>
              <div style={{ fontSize:10, color:C.muted, marginTop:3, lineHeight:1.4 }}>
                {key==="NORMAL"         && "exp=0 occ=0"}
                {key==="UNDER_OCCUPIED" && "either = 1"}
                {key==="SECURE"         && "exp=2 occ=2"}
                {key==="OVER_OCCUPIED"  && "either > 2"}
                {key==="TAILGATING"     && "occ > exp"}
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* recent events */}
      <div style={{ background:C.card, border:`1px solid ${C.border}`, borderRadius:11, overflow:"hidden" }}>
        <div style={{ padding:"11px 18px", borderBottom:`1px solid ${C.border}`,
          fontSize:10, color:C.muted, letterSpacing:"0.12em" }}>RECENT EVENTS</div>
        <div style={{ maxHeight:260, overflowY:"auto" }}>
          {(data?.recent_logs ?? []).slice().reverse().map((log, i) => (
            <div key={i} style={{ display:"flex", gap:12, padding:"9px 18px",
              borderBottom:`1px solid ${C.border}`, alignItems:"flex-start" }}>
              <span style={{ color:C.muted, flexShrink:0, fontVariantNumeric:"tabular-nums", fontSize:11, paddingTop:1 }}>
                {fmt(log.ts)}
              </span>
              <Badge label={log.event} color={evtColor(log.event)} />
              <span style={{ color:C.muted, fontSize:11, wordBreak:"break-all" }}>{log.detail}</span>
            </div>
          ))}
          {!data?.recent_logs?.length && (
            <div style={{ padding:20, color:C.muted }}>No events yet.</div>
          )}
        </div>
      </div>
    </div>
  );
}

// ── Cameras ───────────────────────────────────────────────────────────────────
function Cameras() {
  return (
    <div style={{ display:"flex", flexDirection:"column", gap:20 }}>
      <div style={{ display:"grid", gridTemplateColumns:"1fr 1fr", gap:20 }}>
        {["cam1","cam2"].map(id => (
          <div key={id} style={{ background:C.card, border:`1px solid ${C.border}`, borderRadius:12, overflow:"hidden" }}>
            <div style={{ padding:"12px 18px", borderBottom:`1px solid ${C.border}`,
              display:"flex", alignItems:"center", justifyContent:"space-between" }}>
              <span style={{ fontSize:12, fontWeight:600, letterSpacing:"0.08em", color:C.text }}>
                {id === "cam1" ? "CAM1 — ENTRY AUTH" : "CAM2 — ROOM OCCUPANCY"}
              </span>
              <Badge label="LIVE" color={C.green} />
            </div>
            <div style={{ aspectRatio:"16/9", background:"#000", position:"relative" }}>
              <img
                src={`${API}/stream/${id}`}
                alt={id}
                style={{ width:"100%", height:"100%", objectFit:"cover", display:"block" }}
                onError={e => { e.target.style.display = "none"; }}
              />
              <div style={{ position:"absolute", inset:0, display:"flex", alignItems:"center",
                justifyContent:"center", color:C.muted, fontSize:12, pointerEvents:"none",
                background:"rgba(0,0,0,0.6)" }}>
                {id === "cam1" ? "Start cam1_client to see stream" : "Start cam2_client to see stream"}
              </div>
            </div>
          </div>
        ))}
      </div>
      <div style={{ background:C.card, border:`1px solid ${C.border}`, borderRadius:10, padding:"14px 18px",
        fontSize:12, color:C.muted, lineHeight:1.7 }}>
        Streams are MJPEG pushed from each camera client.<br/>
        CAM1 annotates recognised persons with coloured bounding boxes (green=known, red=unknown).<br/>
        CAM2 annotates all tracked persons with track IDs.
      </div>
    </div>
  );
}

// ── Enrollment ────────────────────────────────────────────────────────────────
function Enrollment() {
  const [employees, setEmployees] = useState([]);
  const [form, setForm]   = useState({ emp_id:"", name:"", department:"", role:"" });
  const [editId, setEditId] = useState(null);
  const [editForm, setEditForm] = useState({});
  const [msg, setMsg]     = useState(null);
  const [busy, setBusy]   = useState(false);

  const load = async () => {
    try { setEmployees(await (await fetch(`${API}/enrollment/list`)).json()); } catch {}
  };
  useEffect(() => { load(); }, []);

  const flash = (type, text) => { setMsg({type,text}); setTimeout(()=>setMsg(null),4500); };
  const sf = k => v => setForm(p=>({...p,[k]:v}));
  const sef = k => v => setEditForm(p=>({...p,[k]:v}));

  const create = async () => {
    if (!form.emp_id||!form.name) return flash("error","Employee ID and Name are required.");
    setBusy(true);
    try {
      const r = await fetch(`${API}/enrollment/create`, {
        method:"POST", headers:{"Content-Type":"application/json"},
        body: JSON.stringify(form)
      });
      if (!r.ok) return flash("error",(await r.json()).detail||"Failed.");
      flash("success",`${form.name} registered. Use enrollment_cli to add face samples.`);
      setForm({emp_id:"",name:"",department:"",role:""});
      await load();
    } finally { setBusy(false); }
  };

  const del = async id => {
    if (!confirm(`Delete ${id}?`)) return;
    await fetch(`${API}/enrollment/${id}`, { method:"DELETE" });
    await load();
  };

  const saveEdit = async id => {
    await fetch(`${API}/enrollment/${id}`, {
      method:"PUT", headers:{"Content-Type":"application/json"},
      body: JSON.stringify(editForm)
    });
    setEditId(null); await load();
  };

  return (
    <div style={{ display:"flex", flexDirection:"column", gap:20 }}>
      {msg && (
        <div style={{ background:msg.type==="error"?C.redDim:C.greenDim,
          border:`1px solid ${msg.type==="error"?C.red:C.green}`,
          borderRadius:8, padding:"11px 16px", fontSize:13,
          color:msg.type==="error"?C.red:C.green }}>
          {msg.text}
        </div>
      )}

      {/* form */}
      <div style={{ background:C.card, border:`1px solid ${C.border}`, borderRadius:12, padding:22 }}>
        <div style={{ fontSize:10, color:C.muted, letterSpacing:"0.12em", marginBottom:18 }}>REGISTER EMPLOYEE</div>
        <div style={{ display:"grid", gridTemplateColumns:"1fr 1fr", gap:12 }}>
          <Input label="Employee ID *" value={form.emp_id} onChange={sf("emp_id")} placeholder="EMP001" />
          <Input label="Full Name *"   value={form.name}   onChange={sf("name")}   placeholder="Jane Smith" />
          <Input label="Department"    value={form.department} onChange={sf("department")} placeholder="Engineering" />
          <Input label="Role"          value={form.role}   onChange={sf("role")}   placeholder="Software Engineer" />
        </div>
        <div style={{ marginTop:16, display:"flex", alignItems:"center", gap:14 }}>
          <Btn onClick={create} disabled={busy}>{busy?"Saving…":"Register"}</Btn>
          <span style={{ fontSize:11, color:C.muted }}>
            After registering, run <code style={{color:C.accent}}>python run.py enroll</code> to capture face embeddings.
          </span>
        </div>
      </div>

      {/* list */}
      <div style={{ background:C.card, border:`1px solid ${C.border}`, borderRadius:12, overflow:"hidden" }}>
        <div style={{ padding:"11px 18px", borderBottom:`1px solid ${C.border}`,
          fontSize:10, color:C.muted, letterSpacing:"0.12em" }}>
          EMPLOYEES — {employees.length}
        </div>
        {!employees.length && (
          <div style={{ padding:24, color:C.muted }}>No employees registered.</div>
        )}
        {employees.map(emp => (
          <div key={emp.emp_id} style={{ display:"flex", alignItems:"center", gap:14,
            padding:"12px 18px", borderBottom:`1px solid ${C.border}` }}>
            <div style={{ width:34,height:34,borderRadius:"50%",
              background:"#1a2040",display:"flex",alignItems:"center",
              justifyContent:"center",color:C.accent,fontWeight:700,fontSize:13,flexShrink:0 }}>
              {emp.name.charAt(0).toUpperCase()}
            </div>

            {editId===emp.emp_id ? (
              <div style={{ flex:1, display:"grid", gridTemplateColumns:"1fr 1fr 1fr", gap:10 }}>
                <Input label="Name"       value={editForm.name}       onChange={sef("name")}       placeholder="" />
                <Input label="Department" value={editForm.department} onChange={sef("department")} placeholder="" />
                <Input label="Role"       value={editForm.role}       onChange={sef("role")}       placeholder="" />
              </div>
            ) : (
              <div style={{ flex:1 }}>
                <div style={{ fontWeight:600 }}>{emp.name}</div>
                <div style={{ fontSize:11, color:C.muted, marginTop:2 }}>
                  {emp.emp_id}{emp.department?` · ${emp.department}`:""}{emp.role?` · ${emp.role}`:""}
                </div>
              </div>
            )}

            <div style={{ display:"flex", gap:8, flexShrink:0 }}>
              {editId===emp.emp_id ? (
                <>
                  <Btn variant="success" small onClick={()=>saveEdit(emp.emp_id)}>Save</Btn>
                  <Btn variant="ghost"   small onClick={()=>setEditId(null)}>Cancel</Btn>
                </>
              ) : (
                <>
                  <Btn variant="ghost"  small onClick={()=>{setEditId(emp.emp_id);setEditForm({name:emp.name,department:emp.department||"",role:emp.role||""})}}>Edit</Btn>
                  <Btn variant="danger" small onClick={()=>del(emp.emp_id)}>Delete</Btn>
                </>
              )}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

// ── Audit Log ─────────────────────────────────────────────────────────────────
function AuditLog() {
  const [logs, setLogs] = useState([]);
  const [filter, setFilter] = useState("");

  useEffect(() => {
    const fetch_ = async () => {
      try { setLogs(await (await fetch(`${API}/logs?limit=300`)).json()); } catch {}
    };
    fetch_();
    const id = setInterval(fetch_, 5000);
    return () => clearInterval(id);
  }, []);

  const filtered = logs.slice().reverse()
    .filter(l => !filter || l.event.toUpperCase().includes(filter.toUpperCase()) || l.detail.includes(filter));

  return (
    <div style={{ display:"flex", flexDirection:"column", gap:14 }}>
      <div style={{ display:"flex", gap:12, alignItems:"center" }}>
        <input value={filter} onChange={e=>setFilter(e.target.value)}
          placeholder="Filter by event or detail…"
          style={{ flex:1, background:C.card, border:`1px solid ${C.borderHi}`,
            borderRadius:7, padding:"8px 13px", color:C.text, fontSize:12, outline:"none" }} />
        <span style={{ fontSize:11, color:C.muted, whiteSpace:"nowrap" }}>{filtered.length} entries</span>
      </div>

      <div style={{ background:C.card, border:`1px solid ${C.border}`, borderRadius:11, overflow:"hidden" }}>
        <div style={{ maxHeight:"65vh", overflowY:"auto" }}>
          {filtered.map((log,i) => (
            <div key={i} style={{ display:"grid", gridTemplateColumns:"80px 160px 1fr",
              gap:12, padding:"9px 18px", borderBottom:`1px solid ${C.border}`, fontSize:11, alignItems:"start" }}>
              <span style={{ color:C.muted, fontVariantNumeric:"tabular-nums" }}>{fmt(log.ts)}</span>
              <Badge label={log.event} color={evtColor(log.event)} />
              <span style={{ color:C.muted, wordBreak:"break-all" }}>{log.detail}</span>
            </div>
          ))}
          {!filtered.length && <div style={{ padding:24, color:C.muted }}>No entries.</div>}
        </div>
      </div>
    </div>
  );
}
