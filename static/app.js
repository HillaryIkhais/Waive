const ORDER = ["INTAKE", "EVIDENCE_PINNED", "VERIFIED", "ASSESSED", "AUTHORIZED", "SUBMITTING", "SUBMITTED"];
const TERMINAL = new Set(["SUBMITTED", "REFUSED", "NEEDS_REVIEW", "KILLED", "UNRESOLVED"]);
const STOPPED = new Set(["REFUSED", "NEEDS_REVIEW", "KILLED", "UNRESOLVED"]);
let meta = null;
let current = null;
let selected = "A";
let lastSequence = -1;
let renderedCase = null;
let live = false;
let posting = false;
let startedAt = 0;
let clockTimer = null;

const $ = (id) => document.getElementById(id);
const api = async (path, options = {}) => {
  const response = await fetch(path, {
    headers: {"Content-Type": "application/json"},
    ...options,
    body: options.body ? JSON.stringify(options.body) : undefined,
  });
  const payload = await response.json();
  if (!response.ok) throw new Error(payload.detail || JSON.stringify(payload));
  return payload;
};
const toast = (message) => {
  const node = $("toast");
  node.textContent = message;
  node.classList.add("show");
  clearTimeout(node._timer);
  node._timer = setTimeout(() => node.classList.remove("show"), 4200);
};
const clock = (ms) => {
  const total = Math.max(0, Math.floor(ms / 1000));
  return `${String(Math.floor(total / 60)).padStart(2, "0")}:${String(total % 60).padStart(2, "0")}`;
};

function tickClock() {
  if (!startedAt) return;
  const value = clock(performance.now() - startedAt);
  $("run-clock").textContent = value;
  $("monitor-clock").textContent = value;
}

function setLive(on) {
  live = on;
  $("live-chip").textContent = on ? "LIVE" : "IDLE";
  $("live-chip").classList.toggle("live", on);
  document.querySelector(".monitor").classList.toggle("live", on);
  if (on) {
    startedAt = performance.now();
    clearInterval(clockTimer);
    clockTimer = setInterval(tickClock, 250);
    tickClock();
  } else {
    clearInterval(clockTimer);
    clockTimer = null;
  }
}

function setPhase(state) {
  const root = document.documentElement;
  root.classList.toggle("halted", STOPPED.has(state));
  if (STOPPED.has(state)) root.dataset.phase = "halt";
  else if (state === "SUBMITTING") root.dataset.phase = "3";
  else if (state === "AUTHORIZED" || state === "ASSESSED") root.dataset.phase = "2";
  else if (TERMINAL.has(state)) root.dataset.phase = "4";
  else root.dataset.phase = "1";
}

function renderEvents(audit) {
  const node = $("live-events");
  const signature = audit.map((event) => event.sequence).join(",");
  if (node.dataset.signature === signature) return;
  node.dataset.signature = signature;
  node.innerHTML = "";
  if (!audit.length) {
    node.innerHTML = '<div class="event empty">No events yet. The stream advances while the agent works.</div>';
    return;
  }
  audit.slice().reverse().slice(0, 7).forEach((event, index) => {
    const div = document.createElement("div");
    div.className = "event" + (index === 0 ? " latest" : "");
    const seq = String(event.sequence).padStart(3, "0");
    const stamp = (event.timestamp || "").slice(11, 19) || "--:--:--";
    const code = event.reason_code || "—";
    div.innerHTML = `<span class="seq">${seq}</span><span>${stamp} · ${event.actor} → ${event.action}</span><span class="code">${code}</span>`;
    node.appendChild(div);
  });
}

const GLYPHS = {
  A: '<svg viewBox="0 0 28 28"><rect x="4" y="4" width="20" height="20"/><rect x="9" y="9" width="10" height="10"/><path d="M14 1v5M14 22v5M1 14h5M22 14h5"/></svg>',
  B: '<svg viewBox="0 0 28 28"><circle cx="14" cy="14" r="10"/><path d="M7 21L21 7"/><path d="M14 2v4M14 22v4"/></svg>',
  C: '<svg viewBox="0 0 28 28"><path d="M14 2l10 4v8c0 6-4 9-10 12C8 23 4 20 4 14V6z"/><path d="M9 14l4 4 6-8"/></svg>',
};

async function loadMeta() {
  meta = await api("/api/meta");
  $("env-badge").textContent = `${meta.fileclerk_mode.toUpperCase()} FILECLERK · ${meta.guidance_mode.toUpperCase()} GUIDANCE · SANDBOX`;
  const holder = $("scenarios");
  holder.innerHTML = "";
  meta.scenarios.forEach((scenario) => {
    const button = document.createElement("button");
    button.className = "scenario" + (scenario.id === selected ? " active" : "");
    button.dataset.id = scenario.id;
    button.innerHTML = `<span class="glyph">${GLYPHS[scenario.id] || GLYPHS.A}</span><span class="case-id">CASE ${scenario.id}</span><b>${scenario.title}</b><span>${scenario.subtitle}</span><span class="meta">LOCAL FIXTURE · SINGLE INITIAL APPEAL</span>`;
    button.onclick = () => selectScenario(scenario.id);
    holder.appendChild(button);
  });
  await refreshKill();
}

function selectScenario(id) {
  selected = id;
  document.querySelectorAll(".scenario").forEach((node) => node.classList.toggle("active", node.dataset.id === id));
}

async function createCase() {
  current = await api("/api/cases", {method: "POST", body: {scenario_id: selected}});
  $("authorize-btn").disabled = false;
  $("run-btn").disabled = true;
  lastSequence = -1;
  renderedCase = null;
  await loadCase(current.id, {force: true});
  history.replaceState({}, "", `/?case=${encodeURIComponent(current.id)}`);
  toast(`Case ${current.id} created. Synthetic record; no filing attempted.`);
}

async function authorize() {
  if (!current) return;
  await api(`/api/cases/${current.id}/authorize`, {method: "POST", body: {actor: "director"}});
  $("run-btn").disabled = false;
  toast("Director authorization recorded for exactly one appeal.");
  await loadCase(current.id, {force: true});
}

async function run() {
  if (!current || posting) return null;
  const caseId = current.id;
  posting = true;
  $("run-btn").disabled = true;
  $("authorize-btn").disabled = true;
  setLive(true);
  $("live-state").textContent = "RUNNING";
  $("live-sub").textContent = "Extracting → verifying → deciding → executing. Refreshed from the audit chain.";
  $("live-progress").style.width = "4%";
  toast("Agent working: extracting, verifying, deciding, executing.");

  // The POST blocks until the agent finishes; the UI keeps reading case state
  // while it runs so judges can watch each transition, not just the final result.
  const poller = setInterval(() => {
    loadCase(caseId, {silent: true}).catch(() => {});
  }, 180);

  try {
    const result = await api(`/api/cases/${caseId}/run`, {method: "POST", body: {}});
    await loadCase(caseId, {force: true});
    toast(`${result.state}: ${result.reason || "case completed"}`);
    return result;
  } finally {
    clearInterval(poller);
    setLive(false);
    posting = false;
    $("authorize-btn").disabled = false;
  }
}

async function loadCase(id, options = {}) {
  const data = await api(`/api/cases/${id}`);
  const sequence = data.audit.length ? data.audit[data.audit.length - 1].sequence : 0;
  if (!options.force && renderedCase === id && sequence < lastSequence) return data;
  lastSequence = sequence;
  renderedCase = id;
  current = data.case;
  renderCase(data);
  return data;
}

function renderCase(data) {
  const c = data.case;
  const state = c.state;
  const chip = $("state-chip");
  chip.textContent = state;
  chip.className = "pill" + (state === "SUBMITTED" ? " ok" : STOPPED.has(state) ? " bad" : "");
  setPhase(state);
  const graphStage = state === "EVIDENCE_PINNED" ? "evidence"
    : state === "VERIFIED" ? "verified"
    : state === "AUTHORIZED" || state === "ASSESSED" ? "decision"
    : state === "SUBMITTING" || state === "SUBMITTED" ? "action"
    : STOPPED.has(state) ? "halt" : "idle";
  $("tracegraph").dataset.stage = graphStage;

  $("live-state").textContent = state.replaceAll("_", " ");
  const latest = data.audit[data.audit.length - 1];
  $("live-sub").textContent = latest
    ? `${latest.actor} · ${latest.action}${c.reason_code ? ` · ${c.reason_code}` : ""}`
    : "Evidence received. No decision yet.";
  $("live-chip").textContent = live ? "LIVE" : TERMINAL.has(state) ? "SETTLED" : "IDLE";
  $("live-chip").classList.toggle("live", live);
  $("audit-count").textContent = String(data.audit.length);
  const browserActions = data.audit.filter((event) =>
    ["browser", "one-shot-guard"].includes(event.actor) && /submit|reconcile/.test(event.action)
  ).length;
  $("browser-actions").textContent = String(browserActions);

  const stateIndex = ORDER.indexOf(state);
  let achieved = state === "SUBMITTED" ? ORDER.length : Math.max(0, stateIndex + 1);
  if (state === "REFUSED" || state === "NEEDS_REVIEW" || state === "KILLED") achieved = 4;
  $("live-progress").style.width = `${Math.round(achieved / ORDER.length * 100)}%`;
  document.querySelectorAll(".pipeline div").forEach((node) => {
    const index = ORDER.indexOf(node.dataset.stage);
    const failed = STOPPED.has(state) && index === (stateIndex >= 0 ? stateIndex : 3);
    node.classList.toggle("failed", failed);
    node.classList.toggle("active", !failed && !TERMINAL.has(state) && index === achieved - 1);
    node.classList.toggle("done", !failed && index < achieved - (TERMINAL.has(state) ? 0 : 1));
  });

  const decision = $("decision");
  decision.className = "decision " + (c.verdict || "");
  if (c.verdict) {
    decision.dataset.stamp = c.reason_code || c.verdict;
    decision.innerHTML = `<strong>${c.verdict} · ${c.reason_code}</strong><br>${c.reason || ""}`;
  } else {
    delete decision.dataset.stamp;
    decision.textContent = "Evidence received. No decision yet.";
  }
  const chainHead = data.audit[data.audit.length - 1];
  $("hash-head").textContent = (chainHead && chainHead.hash ? chainHead.hash : "0".repeat(16)).slice(0, 16);
  $("verification").textContent = JSON.stringify(c.data.verification || {}, null, 2);
  $("submission").textContent = JSON.stringify(c.data.submission || {status: "no browser action"}, null, 2).slice(0, 1400);

  const ledger = $("ledger");
  ledger.innerHTML = "";
  data.ledger.forEach((entry) => {
    const div = document.createElement("div");
    div.className = "claim " + entry.verdict;
    div.innerHTML = `<div class="row"><span>${entry.claim}</span><span class="tag">${entry.verdict}</span></div><q>${entry.quote}</q>`;
    ledger.appendChild(div);
  });

  const audit = $("audit");
  audit.innerHTML = "";
  data.audit.slice().reverse().slice(0, 14).forEach((event) => {
    const div = document.createElement("div");
    div.textContent = `${event.sequence} · ${event.actor} · ${event.action} · ${event.reason_code}`;
    audit.appendChild(div);
  });
  renderEvents(data.audit);
}

async function refreshKill() {
  const state = await api("/api/kill");
  $("kill-btn").textContent = `Kill switch: ${state.enabled ? "ENGAGED" : "armed"}`;
  $("kill-btn").classList.toggle("engaged", state.enabled);
}

async function toggleKill() {
  const enabled = !$("kill-btn").textContent.includes("ENGAGED");
  const state = await api("/api/kill", {method: "POST", body: {enabled}});
  toast(state.enabled ? "Kill switch engaged. Browser actions will stop." : "Kill switch disarmed.");
  await refreshKill();
}

async function verify() {
  const result = await api("/api/verify");
  toast(result.ok ? `Trace verified: ${result.audit.events} events, ${result.portal_appeals} portal records.` : `Verification failed: ${JSON.stringify(result)}`);
}

async function autoDemo() {
  $("auto-btn").disabled = true;
  for (const scenario of meta.scenarios) {
    selectScenario(scenario.id);
    $("queue-state").textContent = `${scenario.id} · INTAKE`;
    await createCase();
    await authorize();
    $("queue-state").textContent = `${scenario.id} · RUNNING`;
    await run();
    $("queue-state").textContent = `${scenario.id} · ${current.state}`;
  }
  $("queue-state").textContent = "VERIFYING";
  await verify();
  $("queue-state").textContent = "COMPLETE";
  $("auto-btn").disabled = false;
}

$("kill-btn").onclick = toggleKill;
$("verify-btn").onclick = verify;
$("auto-btn").onclick = autoDemo;
$("authorize-btn").onclick = authorize;
$("run-btn").onclick = run;
loadMeta()
  .then(() => {
    const requested = new URLSearchParams(location.search).get("case");
    if (requested) loadCase(requested, {force: true}).catch((error) => toast(error.message));
  })
  .catch((error) => toast(error.message));
