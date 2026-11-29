const ORDER = ["INTAKE", "EVIDENCE_PINNED", "VERIFIED", "ASSESSED", "AUTHORIZED", "SUBMITTING", "SUBMITTED"];
let meta = null;
let current = null;
let selected = "A";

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
  setTimeout(() => node.classList.remove("show"), 4200);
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
    button.innerHTML = `<b>${scenario.id} · ${scenario.title}</b><span>${scenario.subtitle}</span>`;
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
  await loadCase(current.id);
  history.replaceState({}, "", `/?case=${encodeURIComponent(current.id)}`);
  toast(`Case ${current.id} created.`);
}

async function authorize() {
  if (!current) return;
  await api(`/api/cases/${current.id}/authorize`, {method: "POST", body: {actor: "director"}});
  $("run-btn").disabled = false;
  toast("Director authorization recorded for exactly one appeal.");
  await loadCase(current.id);
}

async function run() {
  if (!current) return;
  $("run-btn").disabled = true;
  $("authorize-btn").disabled = true;
  toast("Agent working: extracting, verifying, deciding, executing.");
  const result = await api(`/api/cases/${current.id}/run`, {method: "POST", body: {}});
  await loadCase(current.id);
  $("authorize-btn").disabled = false;
  toast(`${result.state}: ${result.reason || "case completed"}`);
}

async function loadCase(id) {
  const data = await api(`/api/cases/${id}`);
  current = data.case;
  renderCase(data);
}

function renderCase(data) {
  const c = data.case;
  const state = c.state;
  $("state-chip").textContent = state;
  const decision = $("decision");
  decision.className = "decision " + (c.verdict || "");
  if (c.verdict) {
    decision.innerHTML = `<strong>${c.verdict} · ${c.reason_code}</strong><br>${c.reason || ""}`;
  } else {
    decision.textContent = "Evidence received. No decision yet.";
  }
  const achieved = state === "SUBMITTED" ? ORDER.length : ORDER.indexOf(state) + 1;
  const failed = ["REFUSED", "NEEDS_REVIEW", "KILLED"].includes(state);
  document.querySelectorAll(".pipeline div").forEach((node) => {
    const index = ORDER.indexOf(node.dataset.stage);
    node.classList.toggle("active", !failed && index < achieved);
    node.classList.toggle("failed", failed && index === Math.max(ORDER.indexOf("ASSESSED"), achieved - 1));
  });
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
}

async function refreshKill() {
  const state = await api("/api/kill");
  $("kill-btn").textContent = `Kill switch: ${state.enabled ? "ENGAGED" : "armed"}`;
  $("kill-btn").style.background = state.enabled ? "#b42318" : "";
}

async function toggleKill() {
  const state = await api("/api/kill", {method: "POST", body: {enabled: !$("kill-btn").textContent.includes("ENGAGED")}});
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
    await createCase();
    await authorize();
    await run();
    await new Promise((resolve) => setTimeout(resolve, 350));
  }
  await verify();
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
    if (requested) loadCase(requested).catch((error) => toast(error.message));
  })
  .catch((error) => toast(error.message));
