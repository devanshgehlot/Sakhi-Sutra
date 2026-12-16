/* Sakhi Sutra leader dashboard (Person 3 scope).
 * Plain JavaScript, no build step, no external scripts.
 * Session values live in memory only; a page reload asks you to sign in again.
 */
"use strict";

const S = {
  base: ["localhost", "127.0.0.1"].includes(location.hostname)
    ? "http://127.0.0.1:8000"
    : "https://sakhi-sutra-api-staging.onrender.com",
  session: "",          // leader session token (X-Sakhi-Session)
  voiceSession: "",     // member session token from the vote booth (X-Voice-Session)
  voiceConsentToken: "", // short-lived consent token used at member verification
  voiceMember: "",
  includeTestDisputes: false,
  privacyStatus: "open",
  orderId: "",
  orders: [],
  memberCredentialNotice: null,
  view: "connect",
  order: null,
  evaluation: null,
  cashflowTerms: "A",
  proposal: null,
  settlement: null,
  votes: { price_override: null, rules: null, payout_approval: null },
  rules: null,
  boothMessage: "",
  voicePreview: null,
};

const $ = (sel, root = document) => root.querySelector(sel);
const main = $("#main");

/* ---------- helpers ---------- */

function esc(value) {
  return String(value ?? "")
    .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;").replace(/'/g, "&#39;");
}

function rs(amount) {
  if (amount === null || amount === undefined) return "n/a";
  const n = Math.round(Number(amount));
  return (n < 0 ? "-Rs " : "Rs ") + Math.abs(n).toLocaleString("en-IN");
}

function hours(hundredths) {
  return (Number(hundredths) / 100).toLocaleString("en-IN", { maximumFractionDigits: 2 }) + " hours";
}

function toast(message, isError = false) {
  const el = $("#toast");
  el.textContent = message;
  el.className = "toast" + (isError ? " error" : "");
  el.hidden = false;
  clearTimeout(toast.timer);
  toast.timer = setTimeout(() => { el.hidden = true; }, 4000);
}

function pretty(value) {
  if (value === null || value === undefined || value === "") return "none";
  if (typeof value === "object") return JSON.stringify(value);
  return String(value);
}

function scoreBreakdown(components) {
  if (!components || typeof components !== "object") return '<span class="muted">No score details</span>';
  const labels = {
    skill: "Skill match",
    availability: "Availability",
    quality: "Quality",
    fairness_debt: "Fairness adjustment",
    fairness_history_available: "Historical fairness data",
  };
  return `<div class="score-breakdown">${Object.entries(components).map(([key, value]) => {
    const label = labels[key] || key.replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
    const display = key === "fairness_history_available"
      ? (value ? "Available" : "Not available")
      : (key === "fairness_debt" ? Number(value).toLocaleString("en-IN") : `${esc(value)}${typeof value === "number" ? "/100" : ""}`);
    return `<span class="score-item"><span class="score-label">${esc(label)}</span><strong>${display}</strong></span>`;
  }).join("")}</div>`;
}

async function api(method, path, body, options = {}) {
  const headers = {};
  if (options.voice) {
    if (S.voiceSession) headers["X-Voice-Session"] = S.voiceSession;
  }
  // Voice consent/verification is still protected by the service API auth.
  // A signed leader session is accepted for the dashboard flow and must
  // accompany the new member session once it exists.
  if (S.session) {
    headers["X-Sakhi-Session"] = S.session;
  }
  if (body !== undefined) headers["Content-Type"] = "application/json";

  let res;
  try {
    res = await fetch(S.base.replace(/\/$/, "") + path, {
      method,
      headers,
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch (cause) {
    const err = new Error(
      `Could not reach ${S.base}. Check that the API is running and that SAKHI_CORS_ORIGINS includes this dashboard's exact origin (${location.origin}).`
    );
    err.cause = cause;
    err.network = true;
    throw err;
  }
  const text = await res.text();
  let data = null;
  try { data = text ? JSON.parse(text) : null; } catch (_) { data = text; }
  if (!res.ok) {
    let detail = res.statusText || "Request failed";
    if (data && data.detail) {
      detail = typeof data.detail === "string" ? data.detail : JSON.stringify(data.detail);
    }
    const err = new Error(detail);
    err.status = res.status;
    // A member PIN/voice-session 401 is expected to be scoped to the member
    // flow. It must never invalidate the separately authenticated leader.
    err.authContext = options.voice ? "voice" : (S.session ? "leader" : "none");
    throw err;
  }
  return data;
}

async function run(label, fn) {
  try {
    const result = await fn();
    return result;
  } catch (err) {
    if (err.status === 401 && err.authContext === "leader" && S.view !== "connect") {
      S.session = "";
      S.orders = [];
      S.orderId = "";
      toast("Your leader session ended. Sign in again.", true);
      go("connect");
    } else {
      toast(`${label}: ${err.message}`, true);
    }
    return undefined;
  }
}

/* ---------- shell ---------- */

function setNav() {
  document.querySelectorAll("[data-nav]").forEach((btn) => {
    if (btn.dataset.nav === S.view) btn.setAttribute("aria-current", "page");
    else btn.removeAttribute("aria-current");
  });
}

function syncShell() {
  const signedIn = Boolean(S.session);
  $(".sidebar").hidden = !signedIn;
  $("#signed-in-actions").hidden = !signedIn;
  $("#order-picker-wrap").hidden = !signedIn;
  $(".layout").classList.toggle("signed-out", !signedIn);
  $("#order-picker").innerHTML = S.orders.map((order) =>
    `<option value="${esc(order.id)}" ${order.id === S.orderId ? "selected" : ""}>${esc(order.buyer)} · ${esc(order.item)} (${esc(order.id)})</option>`
  ).join("");
  if (signedIn && S.order) {
    $("#order-summary").textContent = `${S.order.buyer} · ${S.order.item} · ${S.order.qty} pcs · day ${S.order.current_day} of ${S.order.deadline_day} · ${S.order.status}`;
  } else if (signedIn) {
    $("#order-summary").textContent = "Choose an order";
  } else {
    $("#order-summary").textContent = "Leader sign in";
  }
}

async function loadOrders() {
  const response = await api("GET", "/api/orders");
  S.orders = response.orders || [];
  if (!S.orders.length) throw new Error("There are no orders available for this leader account.");
  if (!S.orders.some((order) => order.id === S.orderId)) S.orderId = S.orders[0].id;
  S.order = await api("GET", `/api/orders/${encodeURIComponent(S.orderId)}`);
  syncShell();
}

async function refreshSummary() {
  const el = $("#order-summary");
  if (!S.session) { el.textContent = "Leader sign in"; return; }
  const order = await run("Order", () => api("GET", `/api/orders/${S.orderId}`));
  if (!order) return;
  S.order = order;
  el.textContent = `${order.buyer} · ${order.item} · ${order.qty} pcs · day ${order.current_day} of ${order.deadline_day} · ${order.status}`;
}

async function go(view) {
  if (view !== S.view) S.boothMessage = "";
  if (view !== "members") S.memberCredentialNotice = null;
  S.view = view;
  syncShell();
  setNav();
  if (!S.session && view !== "connect") {
    main.innerHTML = connectView();
    return;
  }
  const renderer = VIEWS[view];
  main.innerHTML = `<p class="muted">Loading…</p>`;
  try {
    main.innerHTML = await renderer();
  } catch (err) {
    main.innerHTML = `<div class="banner danger">${esc(err.message)}</div>`;
  }
  refreshSummary();
}

/* ---------- connect ---------- */

function connectView() {
  return `
  <section class="login-wrap">
    <div class="card login-card">
      <p class="eyebrow">SAKHI SUTRA · LEADER WORKSPACE</p>
      <h1>Sign in</h1>
      <p class="lead">Use your leader account to review member requests and manage orders.</p>
      <label>Leader username<input id="leader-username" autocomplete="username" required></label>
      <label>Password<input id="leader-password" type="password" autocomplete="current-password" required></label>
      <button class="primary" data-action="signin" type="button">Sign in as leader</button>
      <p class="muted small">Your organization configures this account. API keys and service URLs are managed by the system.</p>
    </div>
  </section>`;
}

/* ---------- quote ---------- */

async function quoteView() {
  const order = await api("GET", `/api/orders/${S.orderId}`);
  S.order = order;
  const c = S.evaluation?.costing ?? order.costing;
  const evaluatedOffer = S.evaluation?.offer;
  const evaluatedMaterials = S.evaluation?.materials_unit;
  const offerValue = evaluatedOffer ?? order.offer ?? c.floor_price;
  const ev = S.evaluation;

  let evalHtml = "";
  if (ev) {
    if (ev.requires_override) {
      evalHtml += `<div class="banner danger"><strong>Loss warning.</strong>
        This offer is below the floor price. You lose ${rs(ev.loss.unit)} per piece and ${rs(ev.loss.total)} on the order.
        Accepting needs a passed price-override vote for this order.</div>`;
    } else {
      evalHtml += `<div class="banner info">Offer is at or above floor. Profit ${rs(ev.profit_unit)} per piece, ${rs(ev.total)} on the order.</div>`;
    }
  }

  return `
  <h1>Quote</h1>
  <p class="lead">Costing, offer check, and the price-override vote for below-floor offers.</p>
  <div class="tiles">
    <div class="tile"><div class="label">Floor price</div><div class="value">${rs(c.floor_price)}</div></div>
    <div class="tile"><div class="label">Target price</div><div class="value">${rs(c.target_price)}</div></div>
    <div class="tile"><div class="label">Quote</div><div class="value">${rs(order.quote)}</div></div>
    <div class="tile"><div class="label">Buyer offer</div><div class="value">${rs(evaluatedOffer ?? order.offer)}</div></div>
  </div>
  <div class="grid">
    <div class="card">
      <h2>Costing</h2>
      <table>
        <tr><td>Materials</td><td class="num">${rs(c.materials_total)}</td></tr>
        <tr><td>Wages</td><td class="num">${rs(c.wages_total)}</td></tr>
        <tr><td>Overhead</td><td class="num">${rs(c.overhead_total)}</td></tr>
        <tr><td>Materials per piece</td><td class="num">${rs(evaluatedMaterials ?? order.materials_unit)}</td></tr>
      </table>
    </div>
    <div class="card">
      <h2>Evaluate an offer</h2>
      <div class="row">
        <label>Buyer offer (rupees)<input id="offer" type="number" min="0" step="1" value="${esc(offerValue)}"></label>
        <label>Materials per piece<input id="materials" type="number" min="0" step="1" value="${esc(evaluatedMaterials ?? order.materials_unit)}"></label>
      </div>
      <button class="primary" data-action="evaluate-offer" type="button">Evaluate</button>
      ${evalHtml}
      ${ev && ev.requires_override ? overrideVoteHtml() : ""}
      <div class="row" style="margin-top:12px">
        <button class="primary" data-action="accept-offer" type="button" ${ev ? "" : "disabled"}>Accept offer</button>
      </div>
    </div>
  </div>
  ${boothHtml("price_override")}`;
}

function overrideVoteHtml() {
  const vote = S.votes.price_override;
  return `
  <div class="card" style="margin-top:12px">
    <h3>Price-override vote</h3>
    ${vote ? `<p class="small">Vote <span class="mono">${esc(vote.id)}</span> · ${vote.passed ? '<span class="badge ok">Passed</span>' : '<span class="badge">Open</span>'}</p>`
           : `<label>Reason (required)<input id="override-reason" placeholder="Why accept a below-floor price?"></label>
              <button data-action="create-vote" data-type="price_override" type="button">Open vote</button>`}
    ${vote ? `<button class="small-btn" data-action="refresh-vote" data-type="price_override" type="button">Refresh vote</button>` : ""}
  </div>`;
}

/* ---------- vote booth (member PIN sessions cast the votes) ---------- */

function boothHtml(type) {
  const vote = S.votes[type];
  if (!vote) return "";
  if (vote.passed) {
    return `<div class="card"><h2>Vote booth</h2><p class="small"><span class="badge ok">Passed</span> Vote <span class="mono">${esc(vote.id)}</span> is closed.</p></div>`;
  }
  return `
  <div class="card">
    <h2>Vote booth</h2>
    <p class="muted small">Each voter casts with their own PIN. The leader cannot cast for members.</p>
    <p class="small">Open vote <span class="mono">${esc(vote.id)}</span> · ${vote.passed ? '<span class="badge ok">Passed</span>' : '<span class="badge">Open</span>'}</p>
    <p class="small">This helper records your vote and member actions for the work record. It does not record call audio in this prototype. Your leader can review those details. You can decline or stop at any time.</p>
    <div class="row">
      <label>Member ID<input id="booth-member" value="${esc(S.voiceMember)}" placeholder="1"></label>
      <label>PIN<input id="booth-pin" type="password" inputmode="numeric" placeholder="4 digits"></label>
      <label class="check consent-inline"><input id="booth-consent" type="checkbox"> I agree to continue</label>
      <button data-action="booth-verify" type="button">Verify member</button>
      <button class="small-btn" data-action="booth-decline" type="button">Decline and cancel</button>
    </div>
    ${S.voiceSession ? `<p class="small">Verified member ${esc(S.voiceMember)}.</p>
      <div class="row">
        <button class="primary" data-action="booth-cast" data-vote="${esc(vote.id)}" data-choice="true" type="button">Vote yes</button>
        <button class="danger" data-action="booth-cast" data-vote="${esc(vote.id)}" data-choice="false" type="button">Vote no</button>
        <button class="small-btn" data-action="refresh-vote" data-type="${esc(type)}" type="button">Refresh tally</button>
      </div>` : ""}
    <h3>Leader vote</h3>
    <p class="muted small">Quorum needs the leader's own vote. It is cast with your leader session.</p>
    <div class="row">
      <button class="primary" data-action="leader-cast" data-vote="${esc(vote.id)}" data-type="${esc(type)}" data-choice="true" type="button">Leader votes yes</button>
      <button class="danger" data-action="leader-cast" data-vote="${esc(vote.id)}" data-type="${esc(type)}" data-choice="false" type="button">Leader votes no</button>
    </div>
    ${S.boothMessage ? `<p class="small">${esc(S.boothMessage)}</p>` : ""}
  </div>`;
}

/* ---------- cash flow ---------- */

function cashflowSvg(series) {
  const W = 640, H = 260, P = 36;
  const days = series.map((d) => d.day);
  const bal = series.map((d) => d.balance);
  const minD = Math.min(...days), maxD = Math.max(...days);
  const minB = Math.min(0, ...bal), maxB = Math.max(0, ...bal);
  const x = (d) => P + ((d - minD) / ((maxD - minD) || 1)) * (W - 2 * P);
  const y = (b) => H - P - ((b - minB) / ((maxB - minB) || 1)) * (H - 2 * P);
  const pts = series.map((d) => `${x(d.day).toFixed(1)},${y(d.balance).toFixed(1)}`).join(" ");
  const dots = series.map((d) =>
    `<circle cx="${x(d.day).toFixed(1)}" cy="${y(d.balance).toFixed(1)}" r="3.5" class="dot${d.balance < 0 ? " neg" : ""}">
       <title>Day ${d.day}: ${rs(d.balance)}</title></circle>`).join("");
  return `<svg class="chart" viewBox="0 0 ${W} ${H}" role="img" aria-label="Cash balance by day">
    <line class="zero" x1="${P}" x2="${W - P}" y1="${y(0)}" y2="${y(0)}"></line>
    <polyline class="line" points="${pts}"></polyline>
    ${dots}
    <text class="axis" x="${P}" y="${H - 8}">Day ${minD}</text>
    <text class="axis" x="${W - P}" y="${H - 8}" text-anchor="end">Day ${maxD}</text>
  </svg>`;
}

async function cashflowView() {
  const plan = await api("GET", `/api/orders/${S.orderId}/cashflow?terms=${encodeURIComponent(S.cashflowTerms)}`);
  const gapBanner = plan.material_funding_gap > 0
    ? `<div class="banner warn">Materials funding gap: ${rs(plan.material_funding_gap)} before the first buyer payment clears.</div>`
    : `<div class="banner info">Materials are fully funded under these terms.</div>`;
  return `
  <h1>Cash flow</h1>
  <p class="lead">Running balance under the selected payment terms. Negative days show where the workshop runs short.</p>
  <div class="row">
    <label>Payment terms
      <select id="terms">
        <option value="A" ${S.cashflowTerms === "A" ? "selected" : ""}>Terms A</option>
        <option value="B" ${S.cashflowTerms === "B" ? "selected" : ""}>Terms B</option>
      </select>
    </label>
    <button data-action="set-terms" type="button">Show terms</button>
  </div>
  <div class="tiles">
    <div class="tile"><div class="label">Revenue</div><div class="value">${rs(plan.revenue_total)}</div></div>
    <div class="tile"><div class="label">Materials</div><div class="value">${rs(plan.materials_total)}</div></div>
    <div class="tile"><div class="label">Materials gap</div><div class="value">${rs(plan.material_funding_gap)}</div></div>
    <div class="tile"><div class="label">Peak gap (full order)</div><div class="value">${rs(plan.full_order_peak_gap)}</div></div>
  </div>
  <p class="muted small">Revenue uses ${plan.price_basis === "accepted_buyer_offer" ? "the accepted buyer offer" : "the current group quote"} of ${rs(plan.unit_price)} per piece.</p>
  ${gapBanner}
  <div class="card">${cashflowSvg(plan.balance_series)}</div>
  <div class="card">
    <h2>Schedule</h2>
    <div class="table-wrap"><table>
      <thead><tr><th>Day</th><th class="num">Inflow</th><th class="num">Outflow</th><th class="num">Balance</th></tr></thead>
      <tbody>${plan.balance_series.map((d) => `
        <tr><td>${d.day}</td><td class="num">${rs(d.inflows)}</td><td class="num">${rs(d.outflows)}</td><td class="num">${rs(d.balance)}</td></tr>`).join("")}
      </tbody>
    </table></div>
  </div>`;
}

/* ---------- rules ---------- */

const PRESET_NOTES = {
  balanced: "Standard retention and rework tolerance.",
  protective: "Higher retention for workshop safety; slower payouts.",
  strict: "Tightest rework limits; most quality checks.",
};

function readableRulesHtml(rules) {
  if (!rules) return `<p class="muted">No rules have been set for this order yet.</p>`;
  const labels = {
    rework_preset: "Selected preset", retention_pct: "Payment retention", liability_cap_pct: "Liability cap",
    liability_level: "Liability assigned to", pay_split: "Wage split", surplus_rule: "Surplus distribution",
    daily_hours_cap: "Daily hours limit", helper_factor: "Helper credit factor", rework_penalty_pct: "Rework penalty",
  };
  const values = Object.entries(labels).filter(([key]) => rules[key] !== undefined)
    .map(([key, label]) => `<tr><th>${esc(label)}</th><td>${esc(String(rules[key]).replace(/_/g, " "))}${key.endsWith("_pct") ? "%" : ""}</td></tr>`).join("");
  const policy = rules.material_loss_policy || {};
  const quorum = rules.quorum || {};
  const extra = [
    ...Object.entries(policy).map(([key, value]) => [
      `Material policy · ${key.replace(/_/g, " ")}`, String(value).replace(/_/g, " ")]),
    ...(quorum.leader !== undefined ? [["Leader vote required", quorum.leader ? "Yes" : "No"]] : []),
    ...(quorum.members_min !== undefined ? [["Minimum member votes", quorum.members_min]] : []),
  ].map(([label, value]) => `<tr><th>${esc(label)}</th><td>${esc(value)}</td></tr>`).join("");
  return `<div class="table-wrap"><table class="readable-rules"><tbody>${values}${extra}</tbody></table></div>`;
}

async function rulesView() {
  const result = await api("GET", `/api/orders/${encodeURIComponent(S.orderId)}/rules`);
  S.rules = result.rules;
  const vote = S.votes.rules;
  const current = result.rules;
  return `
  <h1>Rules vote</h1>
  <p class="lead">The group chooses a rules preset by vote. Rules lock before settlement, and the order cannot change them afterwards.</p>
  <div class="grid">
    ${Object.entries(PRESET_NOTES).map(([name, note]) => `
      <div class="card">
        <h2>${esc(name[0].toUpperCase() + name.slice(1))}</h2>
        <p class="muted small">${esc(note)}</p>
        <button data-action="propose-rules" data-preset="${esc(name)}" type="button">Propose ${esc(name)}</button>
      </div>`).join("")}
  </div>
  ${vote ? `<div class="card">
    <h2>Current proposal</h2>
    <p class="small">Vote <span class="mono">${esc(vote.id)}</span> · preset <strong>${esc(vote.options.rework_preset)}</strong> · ${vote.passed ? '<span class="badge ok">Passed</span>' : '<span class="badge">Open</span>'}</p>
    <div class="row">
      <button class="small-btn" data-action="refresh-vote" data-type="rules" type="button">Refresh tally</button>
      <button class="primary" data-action="apply-rules" type="button" ${vote.passed ? "" : "disabled"}>Apply and lock rules</button>
    </div>
    ${vote.passed ? "" : `<p class="muted small">Apply unlocks once the rules vote passes.</p>`}
  </div>` : ""}
  <div class="card"><h2>Current order rules</h2>${readableRulesHtml(current)}</div>
  ${boothHtml("rules")}`;
}

/* ---------- allocation ---------- */

function allocationView() {
  const p = S.proposal;
  if (!p) {
    return `
    <h1>Allocation</h1>
    <p class="lead">Propose stage teams, review the scores behind each place, then approve or override.</p>
    <div class="card"><button class="primary" data-action="form-teams" type="button">Propose teams</button></div>`;
  }
  const teamCards = p.teams.map((t) => {
    const scores = (t.score_components || []).map((s) => `
      <tr><td class="mono">${esc(s.member_id)}</td>
          <td class="num">${esc(s.score ?? "n/a")}</td>
          <td>${scoreBreakdown(s.components ?? s)}</td></tr>`).join("");
    return `
    <div class="card">
      <h2>${esc(t.stage)} <span class="muted small mono">${esc(t.team_id || "")}</span></h2>
      <p class="small">Stage value ${rs(t.stage_value)}</p>
      <h3>Members</h3>
      <div class="chips">${(t.members || []).map((m) => `<span class="chip">Member ${esc(m)}</span>`).join("") || '<span class="muted small">none</span>'}</div>
      <h3>Bench (helpers)</h3>
      <div class="chips">${(t.bench || []).map((m) => `<span class="chip">Member ${esc(m)}</span>`).join("") || '<span class="muted small">none</span>'}</div>
      <h3>Why these people</h3>
      <div class="table-wrap"><table>
        <thead><tr><th>Member</th><th class="num">Score (0–1)</th><th>Components</th></tr></thead>
        <tbody>${scores || '<tr><td colspan="3" class="muted">No candidate scores.</td></tr>'}</tbody>
      </table></div>
    </div>`;
  }).join("");

  const overrideCards = p.teams.map((t, index) => `
    <section class="allocation-override" data-override-stage>
      <h3>${esc(t.stage)} <span class="muted small">(${esc(t.team_id || "")})</span></h3>
      <label>Working members <span class="muted">Enter member IDs separated by commas.</span>
        <input data-override-members="${index}" value="${esc((t.members || []).join(", "))}" placeholder="e.g. 1, 2, 3">
      </label>
      <label>Bench helpers <span class="muted">Enter available helper IDs separated by commas, or leave blank.</span>
        <input data-override-bench="${index}" value="${esc((t.bench || []).join(", "))}" placeholder="e.g. 5, 6">
      </label>
    </section>`).join("");

  return `
  <h1>Allocation</h1>
  <p class="lead">Proposal <span class="mono">${esc(p.proposal_id)}</span> · historical entitlement shares are not recorded yet, so fairness debt is neutral.</p>
  <div class="grid">${teamCards}</div>
  <div class="card">
    <h2>Decide</h2>
    <div class="row">
      <button class="primary" data-action="approve-teams" type="button">Approve proposed teams</button>
    </div>
    <h3>Override</h3>
    <p class="muted small">Edit member assignments by stage. Separate IDs with commas. Overrides are recorded in the ledger.</p>
    <div class="allocation-override-grid">${overrideCards}</div>
    <label>Reason (required)<input id="teams-reason" placeholder="Why override the proposal?"></label>
    <button data-action="approve-teams-override" type="button">Approve with override</button>
  </div>`;
}

/* ---------- today queue ---------- */

function todayEvidence(item) {
  const evidence = item.evidence || {};
  if (item.kind === "attendance_confirmation") {
    const member = evidence.member_name
      ? `${esc(evidence.member_name)} <span class="muted">(${esc(evidence.member_id)})</span>`
      : esc(evidence.member_id || "Member");
    const amount = evidence.hours_hundredths !== undefined
      ? hours(evidence.hours_hundredths) : "Hours unavailable";
    const flags = Array.isArray(evidence.flags) && evidence.flags.length
      ? `<p class="hours-flags">${evidence.flags.map(esc).join(" · ")}</p>` : "";
    return `<div class="request-evidence attendance-evidence">
      <strong class="request-amount">${esc(amount)}</strong>
      <span>Reported by ${member}</span>
      <span>${esc(item.stage || "Stage")} · Day ${esc(item.day ?? "?")}</span>
      ${flags}
    </div>`;
  }
  if (item.kind === "team_count_confirmation") {
    const member = evidence.member_name
      ? `${esc(evidence.member_name)} (${esc(evidence.member_id)})`
      : esc(evidence.reported_by || evidence.member_id || "Member");
    return `<div class="request-evidence">
      <strong class="request-amount">${esc(evidence.qty ?? "?")} pieces</strong>
      <span>Reported by ${member}</span>
      <span>${esc(item.stage || "Stage")} · Day ${esc(item.day ?? "?")}</span>
    </div>`;
  }
  if (item.kind === "callback_request") {
    const member = evidence.member_name
      ? `${esc(evidence.member_name)} (${esc(evidence.member_id)})`
      : esc(evidence.member_id || "member");
    return `Requested by ${member}${evidence.requested_at ? ` | ${esc(evidence.requested_at)}` : ""}`;
  }
  if (item.kind === "recovery_proposal") {
    const current = evidence.shortfall || {};
    const currentFacts = [
      current.done !== undefined ? `${esc(current.done)} pieces approved` : null,
      current.projected_finish !== undefined && current.stage_qty !== undefined
        ? `projected ${esc(current.projected_finish)} of ${esc(current.stage_qty)} pieces` : null,
      current.shortfall !== undefined ? `${esc(current.shortfall)} pieces short` : null,
      current.risk_band ? `${esc(current.risk_band)} risk` : null,
    ].filter(Boolean).join(" | ");
    const recommended = evidence.recommended;
    const options = Object.entries(evidence.options || {}).map(([name, option]) => {
      const adjustments = [];
      if (option.extra_days !== undefined) adjustments.push(`${esc(option.extra_days)} extra days`);
      if (option.extra_hours_per_member !== undefined) {
        adjustments.push(`${esc(option.extra_hours_per_member)} extra hours per member`);
      }
      const affectedMembers = Array.isArray(option.who_is_affected) ? option.who_is_affected : [];
      const affected = affectedMembers.length
        ? `Affected members: ${affectedMembers.map(esc).join(", ")}` : "";
      const isRecommended = name === recommended;
      return `<div class="recovery-option${isRecommended ? " recommended" : ""}">
        <strong>${esc(name.replace(/_/g, " "))}${isRecommended ? " | Agent recommendation" : ""}</strong>
        <span>Projected finish: ${esc(option.projected_finish)} pieces</span>
        <span>Shortfall: ${esc(option.shortfall)} pieces | ${esc(option.risk_band)} risk</span>
        ${adjustments.length ? `<span>${adjustments.join(" | ")}</span>` : ""}
        ${affected ? `<span>${affected}</span>` : ""}
        ${option.explanation ? `<span class="muted">${esc(option.explanation)}</span>` : ""}
      </div>`;
    }).join("");
    return `<div class="recovery-evidence">
      ${current.stage ? `<strong>${esc(current.stage)} current outlook</strong>` : ""}
      ${currentFacts ? `<div>${currentFacts}</div>` : ""}
      ${options ? `<div class="recovery-options">${options}</div>` : ""}
      ${evidence.buyer_message_draft ? `<div class="recovery-message"><strong>Buyer message draft</strong><div>${esc(evidence.buyer_message_draft)}</div></div>` : ""}
    </div>`;
  }
  return Object.entries(evidence)
    .map(([key, value]) => {
      const formatted = Array.isArray(value) ? value.map(pretty).join(", ") : pretty(value);
      return `${esc(key.replace(/_/g, " "))}: ${esc(formatted)}`;
    }).join(" · ");
}

async function todayView() {
  const queue = await api("GET", `/api/orders/${S.orderId}/today?limit=5`);
  const items = queue.items.map((item) => {
    const evidence = todayEvidence(item);
    const actions = (item.actions || []).map((a) => `
      <button class="small-btn ${a.id === "approve" ? "primary" : ""}" data-action="act"
        data-method="${esc(a.method)}" data-path="${esc(a.path)}"
        data-body="${esc(JSON.stringify(a.body ?? null))}" type="button">${esc(a.label)}</button>`).join("");
    return `
    <div class="queue-item">
      <span class="badge ${esc(item.priority)}">${esc(item.priority)}</span>
      <span class="badge">${esc(item.kind.replace(/_/g, " "))}</span>
      <div class="title">${esc(item.title)}</div>
      <div class="muted small">${esc(item.summary)}</div>
      <div class="evidence">${evidence}</div>
      <div class="actions-row">${actions || '<span class="muted small">Review only. No leader action yet.</span>'}</div>
    </div>`;
  }).join("");
  return `
  <h1>Requests inbox</h1>
  <p class="lead">Review member hours and team counts before they affect settlement, and act on recovery decisions. Day ${queue.current_day}. ${queue.has_more ? `${queue.total_count - queue.items.length} more requests are waiting; refresh after clearing this page.` : ""}</p>
  <div class="card">${items || '<p class="muted">Nothing needs a decision right now.</p>'}</div>`;
}

async function buyerOrdersView() {
  const result = await api("GET", "/api/buyer/order-requests?status=all");
  const requests = result.requests || [];
  const pending = requests.filter((request) => ["pending", "buyer_countered"].includes(request.status)).length;
  return `<h1>Buyer orders</h1>
    <p class="lead">Review buyer-submitted requests. Accepting creates a draft order for group review; it does not confirm final price or contract terms. You can also negotiate with the buyer.</p>
    <div class="card"><p><strong>${pending}</strong> awaiting your decision</p>
    ${requests.length ? requests.map((request) => `<article class="card buyer-request">
      <div class="row spread"><div><p class="eyebrow">Request · <code>${esc(request.id)}</code></p><h2>${esc(request.buyer)}</h2></div><span class="badge ${request.status === "pending" ? "urgent" : "ok"}">${esc(request.status.replace(/_/g, " "))}</span></div>
      <p><strong>${esc(request.item)}</strong> · ${esc(request.qty)} pieces · requested deadline ${esc(request.deadline_day)} days</p>
      <p>Buyer offer: <strong>${request.offer == null ? "Not provided" : rs(request.offer) + " per piece"}</strong></p>
      ${request.note ? `<div class="dispute-concern"><strong>Buyer note</strong><p>${esc(request.note)}</p></div>` : ""}
      ${request.leader_message ? `<div class="banner info"><strong>Last response</strong><p>${esc(request.leader_message)}</p>${request.counter_offer != null ? `<p>Counter-offer: ${rs(request.counter_offer)} per piece</p>` : ""}</div>` : ""}
      ${request.buyer_message ? `<div class="dispute-concern"><strong>Buyer response</strong><p>${esc(request.buyer_message)}</p>${request.buyer_counter_offer != null ? `<p>Buyer counter-offer: <strong>${rs(request.buyer_counter_offer)} per piece</strong></p>` : ""}</div>` : ""}
      ${request.order_id ? `<p>Draft order created: <code>${esc(request.order_id)}</code>. Select it in the order menu to review costs and continue the group workflow.</p>` : ""}
      ${["pending", "buyer_countered"].includes(request.status) ? `<div class="row"><button class="primary" data-action="buyer-request-accept" data-id="${esc(request.id)}" type="button">${request.status === "buyer_countered" ? "Accept buyer counter-offer into draft" : "Accept into draft"}</button></div>
        <label>Negotiation message<textarea id="buyer-negotiation-${esc(request.id)}" maxlength="1000" rows="3" placeholder="Explain the proposed change in price, timing, or scope"></textarea></label>
        <label>Counter-offer per piece (optional)<input id="buyer-counter-${esc(request.id)}" type="number" min="0" step="1" inputmode="numeric" placeholder="Whole rupees"></label>
        <button data-action="buyer-request-negotiate" data-id="${esc(request.id)}" type="button">Send negotiation</button>` : ""}
      <p class="muted small">Received ${esc(request.created_at || "")}</p>
    </article>`).join("") : `<p class="muted">No buyer requests yet. Share your separate buyer order-intake link to receive a proposal.</p>`}</div>`;
}

function htmlAttr(value) { return esc(value); }

async function disputesView() {
  const result = await api("GET", `/api/disputes?order_id=${encodeURIComponent(S.orderId)}&include_test=${S.includeTestDisputes}`);
  const disputes = [...(result.disputes || [])].sort((a, b) =>
    Number(a.status !== "open") - Number(b.status !== "open"));
  const openCount = disputes.filter((item) => item.status === "open").length;
  return `<h1>Disputes</h1>
    <p class="lead">${openCount} open · ${disputes.length - openCount} resolved. Review the member’s concern and record the outcome before resolving it.</p>
    <div class="row dispute-toolbar"><button class="small-btn" data-action="toggle-test-disputes" type="button">${S.includeTestDisputes ? "Hide test records" : `Show test records${result.test_records_hidden ? ` (${result.test_records_hidden} hidden)` : ""}`}</button><span class="muted small">Lyzr/staging test-member disputes are hidden from the operational list by default.</span></div>
    ${disputes.length ? disputes.map((item) => `<article class="card dispute-card${item.status === "open" ? " dispute-open" : ""}">
      <div class="row spread"><div><p class="eyebrow">Member dispute · <code>${esc(item.id)}</code></p><h2>${esc(item.member_name || "Member")}</h2><p class="muted small">Member ID: <code>${esc(item.member_id || "unavailable")}</code></p></div><span class="badge ${item.status === "open" ? "urgent" : "ok"}">${esc(item.status)}</span></div>
      <div class="dispute-concern"><strong>Member’s concern</strong><p>${esc(item.description || "No explanation was captured when this dispute was submitted. Contact the member and record their explanation before resolving it.")}</p></div>
      <p class="muted small">Order <code>${esc(item.order_id)}</code>${item.payout_line_id ? ` · payout line <code>${esc(item.payout_line_id)}</code>` : " · No payout line attached"}</p>
      ${item.status === "open" ? `<button class="primary" data-action="resolve-dispute" data-id="${esc(item.id)}" data-payout="${item.payout_line_id ? "true" : "false"}" type="button">Mark resolved</button>` : `<p class="muted small">Resolved. ${item.payout_line_id ? "The related payout remains paused and must be reviewed in Settlement." : ""}</p>`}
    </article>`).join("") : `<div class="card muted">No disputes have been reported for this order.</div>`}`;
}

async function membersView() {
  const [memberResult, teamResult] = await Promise.all([
    api("GET", `/api/members?order_id=${encodeURIComponent(S.orderId)}`),
    api("GET", `/api/orders/${encodeURIComponent(S.orderId)}/teams`),
  ]);
  const teams = teamResult.teams || [];
  const members = memberResult.members || [];
  const assigned = (member) => (member.teams || []).map((team) =>
    `${esc(team.stage)} (${esc(team.team_id)}; ${team.from_day <= Math.max(1, S.order?.current_day || 0) && team.to_day >= Math.max(1, S.order?.current_day || 0) ? "active today" : `active day ${team.from_day}–${team.to_day}`})`).join(", ") || "No team assignment";
  const oneTime = S.memberCredentialNotice ? `<div class="banner warn credential-once"><strong>Show these credentials to the member now.</strong> The PIN is displayed only in this page session and will disappear when you leave this screen.
    <div><strong>Member ID:</strong> <code>${esc(S.memberCredentialNotice.id)}</code> &nbsp; <strong>PIN:</strong> <code>${esc(S.memberCredentialNotice.pin)}</code></div>
    <button class="small-btn" data-action="dismiss-member-credentials" type="button">I have recorded these securely</button></div>` : "";
  return `<h1>Members &amp; PINs</h1>
    <p class="lead">Create a member account for this order, or help a member who is locked out. Share a new PIN privately with that member.</p>
    ${oneTime}
    <div class="card"><h2>Add a member</h2><div class="row">
      <label>Member name<input id="new-member-name" autocomplete="off" required></label>
      <label>Member ID (optional)<input id="new-member-id" autocomplete="off" placeholder="Generated if left blank"></label>
      <label>Assign team<select id="new-member-team">${teams.map((team) => `<option value="${esc(team.id)}">${esc(team.stage)} · ${esc(team.id)}</option>`).join("")}</select></label>
      <label>Account role<select id="new-member-role"><option value="member">Member — can report own hours and concerns</option><option value="team_lead">Team lead — can also report the team’s piece count</option></select></label>
    </div><button class="primary" data-action="create-member" type="button" ${teams.length ? "" : "disabled"}>Create member and generate PIN</button></div>
    <div class="card"><h2>Current members (${members.length})</h2>
      ${members.length ? `<div class="table-wrap"><table><thead><tr><th>Member</th><th>Member ID</th><th>Role</th><th>Assigned team</th><th>PIN status</th><th>Leader actions</th></tr></thead><tbody>
        ${members.map((member) => `<tr><td>${esc(member.name)}</td><td><code>${esc(member.id)}</code></td><td>${member.role === "team_lead" ? "Team lead" : "Member"}</td><td>${assigned(member)}</td>
          <td>${member.pin_locked ? '<span class="badge urgent">Locked</span>' : '<span class="badge ok">Active</span>'}${member.pin_failures ? ` · ${esc(member.pin_failures)} failed attempts` : ""}</td>
          <td class="member-actions">${member.pin_locked ? `<button class="small-btn primary" data-action="unlock-member" data-id="${esc(member.id)}" type="button">Unlock</button>` : ""}
            <button class="small-btn" data-action="reset-member-pin" data-id="${esc(member.id)}" type="button">Reset PIN</button></td></tr>`).join("")}
      </tbody></table></div>` : `<p class="muted">No members are assigned to this order yet.</p>`}</div>`;
}

async function privacyView() {
  const result = await api("GET", `/api/privacy/requests?status=${encodeURIComponent(S.privacyStatus)}`);
  const requests = result.requests || [];
  const filters = ["open", "all", "completed", "retained_partially"];
  const labels = { access: "Access my data", correction: "Correct my data", withdrawal: "Withdraw voice consent",
    erasure: "Erase account / redact data", grievance: "Privacy concern" };
  return `<h1>Privacy requests</h1>
    <p class="lead">Review member requests promptly. An erasure request requires a documented decision; the category selector is an internal review record, not proof of a lawful retention basis.</p>
    <div class="row">${filters.map((status) => `<button class="small-btn ${S.privacyStatus === status ? "primary" : ""}" data-action="privacy-filter" data-status="${status}" type="button">${status.replace(/_/g, " ")}</button>`).join("")}</div>
    ${requests.length ? requests.map((item) => `<article class="card">
      <div class="row spread"><div><p class="eyebrow">${esc(labels[item.request_type] || item.request_type)} · <code>${esc(item.id)}</code></p><h2>${esc(item.member_name || "Former member")}</h2><p class="muted small">Member ID: <code>${esc(item.member_id || "unavailable")}</code> · ${esc(new Date(item.created_at).toLocaleString())}</p></div><span class="badge ${item.status === "open" ? "urgent" : "ok"}">${esc(item.status.replace(/_/g, " "))}</span></div>
      ${item.details ? `<div class="dispute-concern"><strong>Member’s request</strong><p>${esc(item.details)}</p></div>` : `<p class="muted">No additional details were included.</p>`}
      ${item.resolution ? `<p class="small"><strong>Recorded outcome:</strong> ${esc(item.resolution)}</p>` : ""}
      ${item.status === "open" ? privacyActionForm(item) : ""}
    </article>`).join("") : `<div class="card muted">No ${S.privacyStatus === "all" ? "" : `${esc(S.privacyStatus.replace(/_/g, " "))} `}privacy requests found.</div>`}
    <div class="card"><h2>Erasure limits in this prototype</h2><p class="muted">Profile and mutable activity identifiers can be redacted. Work, payout, settlement, team-history, privacy-request and immutable historical ledger records may remain linked. This dashboard records a leader’s review category and explanation; the organization must confirm the actual lawful basis, retention period, and any provider or backup deletion separately.</p></div>`;
}

function privacyActionForm(item) {
  if (item.request_type === "correction") return `<div class="card"><h3>Apply requested corrections</h3><div class="row"><label>Correct name<input id="privacy-name-${esc(item.id)}" maxlength="120"></label><label>Correct phone<input id="privacy-phone-${esc(item.id)}" maxlength="30"></label><label>Correct language<input id="privacy-language-${esc(item.id)}" maxlength="10"></label><label class="check"><input id="privacy-clear-phone-${esc(item.id)}" type="checkbox"> Clear phone number</label></div><button class="primary" data-action="privacy-resolve" data-id="${esc(item.id)}" data-type="correction" type="button">Apply correction and close</button></div>`;
  if (item.request_type === "erasure") return `<div class="card"><h3>Partial redaction review</h3><p class="muted small">This action does not delete the member row, historical ledger entries, retained accounting records, backups, or data already processed by Lyzr. Choose the category that the organization’s privacy/legal reviewer has confirmed and record the reason.</p><div class="row"><label>Retention review category<select id="privacy-basis-${esc(item.id)}"><option value="">Choose category</option><option value="financial_accounting">Financial/accounting record</option><option value="dispute_or_claim">Dispute or claim record</option><option value="audit_integrity">Tamper-evident audit record</option><option value="other">Other (explain)</option></select></label><label>Why must linked data remain?<input id="privacy-rationale-${esc(item.id)}" maxlength="500" placeholder="Record the reviewed reason; do not enter unnecessary personal details"></label><label class="check"><input id="privacy-confirm-${esc(item.id)}" type="checkbox"> I understand this is partial redaction and the retention basis still needs organizational review</label></div><button class="primary" data-action="privacy-resolve" data-id="${esc(item.id)}" data-type="erasure" type="button">Redact profile and record retained data</button></div>`;
  const text = item.request_type === "withdrawal"
    ? "Confirm voice access is disabled and explain any remaining data handling to the member."
    : item.request_type === "access"
      ? "Confirm the member received or was shown their self-service data copy. Do not disclose another member’s records."
      : "Record that the member received a response and the next contact or review path.";
  return `<p class="muted small">${esc(text)}</p><button class="primary" data-action="privacy-resolve" data-id="${esc(item.id)}" data-type="${esc(item.request_type)}" type="button">Record review completed</button>`;
}

async function qualityView() {
  const [result, risk] = await Promise.all([
    api("GET", `/api/quality-checks?order_id=${encodeURIComponent(S.orderId)}&limit=100`),
    api("GET", `/api/orders/${S.orderId}/risk`),
  ]);
  const teams = risk.teams || [];
  return `<h1>Quality checks</h1>
    <p class="lead">Record leader-reviewed samples and inspect the recorded history. Photo review is not automated.</p>
    <div class="card"><h2>Record sample</h2><div class="row">
      <label>Team<select id="quality-team">${teams.map(t => `<option value="${esc(t.team_id)}">${esc(t.stage)} (${esc(t.team_id)})</option>`).join("")}</select></label>
      <label>Day<input id="quality-day" type="number" min="1" value="${Math.max(1, S.order?.current_day || 1)}"></label>
      <label>Sample size<input id="quality-sample" type="number" min="0" value="10"></label>
      <label>Defects<input id="quality-defects" type="number" min="0" value="0"></label>
      <label>Defect tag<input id="quality-tag" placeholder="optional"></label>
      <label>Cause code<input id="quality-cause" placeholder="optional"></label>
      <label>Photo URL<input id="quality-photo" type="url" placeholder="optional evidence URL"></label>
    </div><button class="primary" data-action="record-quality" type="button">Save leader-reviewed sample</button></div>
    <div class="card"><h2>Recorded checks (${result.count})</h2>${genericTable(result.checks)}</div>`;
}

async function recoveryView() {
  const result = await api("GET", `/api/agent-traces?order_id=${encodeURIComponent(S.orderId)}&limit=50`);
  return `<h1>Recovery agent traces</h1><p class="lead">Saved agent inputs, tool calls, output and validator results for this order.</p>
    ${result.traces.length ? result.traces.map(t => `<article class="card"><h2>${esc(t.agent)} <span class="muted small">${esc(t.id)}</span></h2>
      <h3>Validator</h3><pre class="mono">${esc(pretty(t.validator_result))}</pre>
      <h3>Inputs</h3><pre class="mono">${esc(JSON.stringify(t.inputs, null, 2))}</pre>
      <h3>Tool calls</h3><pre class="mono">${esc(JSON.stringify(t.tool_calls, null, 2))}</pre>
      <h3>Output</h3><pre class="mono">${esc(JSON.stringify(t.output, null, 2))}</pre></article>`).join("") : '<div class="card muted">No recovery-agent traces have been saved for this order.</div>'}`;
}

async function callsView() {
  const result = await api("GET", "/api/calls?limit=100");
  const rows = result.calls.map(c => ({
    time: c.ts, member: c.member_name ? `${c.member_name} (${c.member_id})` : (c.member_id || "unknown"),
    language: c.language, events: (c.steps_taken || []).join(", "),
    transcript: c.transcript_ref || "not captured", outcome: c.outcome,
  }));
  return `<h1>Call log</h1><p class="lead">${result.count} persisted voice events. Entries represent individual events; this backend does not store audio or transcripts yet.</p>
    <div class="card">${genericTable(rows)}</div>`;
}

function voiceView() {
  const voiceApiBase = S.base.replace(/\/$/, "");
  const sharedVoiceBackend = voiceApiBase.includes("sakhi-sutra-api-staging.onrender.com");
  const stagingVoiceOrder = S.orderId === "lyzr-staging-test-order";
  return `<h1>Voice integration</h1><p class="lead">The conversational member agent runs in Lyzr Studio. This dashboard page tests the voice API and shows where its records are reviewed.</p>
    <div class="card">
      <h2>Lyzr Voice Agent</h2>
      <p>The saved voice agent is a separate member-facing experience in Lyzr Studio; it does not open inside the leader dashboard. Run it from your existing Voice Agent’s Playground (or its deployed call channel).</p>
      <p class="small">For an end-to-end demo, use the same backend for the Lyzr tools and this dashboard. The dashboard is currently connected to <code>${esc(voiceApiBase || "(not set)")}</code>.</p>
      <p class="small">${sharedVoiceBackend && stagingVoiceOrder
        ? "The dashboard is pointed at the staging API and its dedicated voice test order. Lyzr-submitted hours and counts should appear in Today for leader review."
        : sharedVoiceBackend
          ? `The API is staging, but the selected order is “${esc(S.orderId)}”. Lyzr voice test records use order ID “lyzr-staging-test-order”; set that order ID in Connect to see them.`
          : "This does not match the staging API used by your Lyzr tools. Lyzr submissions are stored in staging, while this dashboard reads a different backend/database. In Connect, set the API base URL to https://sakhi-sutra-api-staging.onrender.com and the order ID to lyzr-staging-test-order, then sign in with the staging service key."}</p>
      <button type="button" data-action="voice-connect-settings">Open API connection settings</button>
    </div>
    <h2>Voice API test panel</h2><p class="lead">This panel directly tests consent, member verification, and prepared messages. It does not start a Lyzr conversation or record call audio.</p>
    <div class="card"><h2>Member verification</h2>
      <p class="small">This helper records details you choose to share, such as hours or team counts, for your work record. It does not record call audio in this prototype. Your leader can review those details. You can decline or stop at any time.</p>
      <label class="check"><input id="booth-consent" type="checkbox"> I agree to continue to member verification.</label><div class="row">
      <label>Member ID<input id="booth-member" value="${esc(S.voiceMember)}" placeholder="1"></label>
      <label>PIN<input id="booth-pin" type="password" inputmode="numeric" placeholder="member PIN"></label>
      <button data-action="booth-verify" type="button">Verify member</button>
      <button class="small-btn" data-action="booth-decline" type="button">Decline and cancel</button>
    </div>${S.voiceSession ? `<p class="small">Verified member ${esc(S.voiceMember)}. Session is held in memory for this page.</p>
      <div class="row"><label>Topic<select id="voice-topic">${["todays_target","team_progress","my_hours","my_earnings","payout_status","dispute_ack","callback_ack"].map(x=>`<option value="${x}">${x.replace(/_/g," ")}</option>`).join("")}</select></label>
      <label>Language<select id="voice-language"><option value="en">English</option></select></label>
      <button class="primary" data-action="voice-preview" type="button">Fetch prepared message</button></div>` : ""}
      ${S.voicePreview ? `<div class="banner info" role="status">${esc(S.voicePreview)}</div>` : ""}</div>`;
}

/* ---------- order health ---------- */

function genericTable(rows) {
  if (!rows || !rows.length) return `<p class="muted">No rows yet.</p>`;
  const keys = Object.keys(rows[0]);
  return `<div class="table-wrap"><table>
    <thead><tr>${keys.map((k) => `<th>${esc(k.replace(/_/g, " "))}</th>`).join("")}</tr></thead>
    <tbody>${rows.map((r) => `<tr>${keys.map((k) => `<td>${esc(pretty(r[k]))}</td>`).join("")}</tr>`).join("")}</tbody>
  </table></div>`;
}

async function healthView() {
  const [targets, risk, rel, order] = await Promise.all([
    api("GET", `/api/orders/${S.orderId}/targets`),
    api("GET", `/api/orders/${S.orderId}/risk`),
    api("GET", "/api/reliability"),
    api("GET", `/api/orders/${S.orderId}`),
  ]);
  const pct = (block) => (block.measured && block.percent !== null ? `${block.percent}%` : "not measured");
  return `
  <h1>Order health</h1>
  <p class="lead">Daily targets, team risk, and delivery record.</p>
  <div class="tiles">
    <div class="tile"><div class="label">On-time delivery</div><div class="value">${esc(pct(rel.on_time_delivery))}</div></div>
    <div class="tile"><div class="label">Rejection rate</div><div class="value">${esc(pct(rel.rejection_rate))}</div></div>
    <div class="tile"><div class="label">Disputes per order</div><div class="value">${esc(rel.disputes_per_order.rate ?? "not measured")}</div></div>
  </div>
  <div class="card">
    <h2>Daily targets</h2>
    ${genericTable(targets.targets)}
  </div>
  <div class="card">
    <h2>Team risk ${risk.stub ? '<span class="badge preview">preview</span>' : ""}</h2>
    ${risk.stub ? `<p class="muted small">Scripted preview until the risk engine is connected.</p>` : ""}
    ${genericTable(risk.teams)}
  </div>
  <div class="card">
    <h2>Buyer portal milestones</h2>
    <p>Sample: <strong>${esc(order.sample_status || "not_available")}</strong> · Delivery confirmation: <strong>${esc(order.delivery_status || "not_available")}</strong></p>
    <p class="muted small">Publish a sample for buyer review, then request delivery confirmation after the order has actually been delivered.</p>
    <div class="row">
      <button data-action="publish-buyer-sample" type="button" ${["submitted", "approved"].includes(order.sample_status) ? "disabled" : ""}>Publish sample for buyer</button>
      <button data-action="request-buyer-delivery" type="button" ${["pending", "confirmed"].includes(order.delivery_status) ? "disabled" : ""}>Request buyer delivery confirmation</button>
    </div>
  </div>
  <div class="card">
    <h2>Record delivery</h2>
    <p class="muted small">Recorded once per order. Unmeasured figures stay blank rather than guessed.</p>
    <div class="row">
      <button data-action="record-delivery" data-on-time="true" type="button">Delivered on time</button>
      <button class="danger" data-action="record-delivery" data-on-time="false" type="button">Delivered late</button>
    </div>
  </div>`;
}

/* ---------- fairness ledger ---------- */

async function fairnessView() {
  const verify = await api("GET", "/api/ledger/verify");
  const rotation = "Fairness debt stays neutral until historical entitlement records exist.";
  const payouts = S.settlement ? S.settlement.payouts : [];
  const byMember = {};
  payouts.forEach((p) => {
    byMember[p.member_id] = byMember[p.member_id] || { gross: 0, net: 0 };
    byMember[p.member_id].gross += p.gross;
    byMember[p.member_id].net += p.net;
  });
  const rows = Object.entries(byMember).map(([id, v]) => ({ member: id, gross: rs(v.gross), net: rs(v.net) }));
  return `
  <h1>Fairness ledger</h1>
  <p class="lead">Who received what, and whether the record is intact.</p>
  <div class="banner info">Historical entitlement shares are not recorded yet, so fairness debt is neutral. Shown below is value received in the current settlement draft only.</div>
  <div class="card">
    <h2>Ledger integrity</h2>
    <p class="small">${verify.ok
      ? '<span class="badge ok">Verified</span> ' + esc(verify.entries_checked) + " entries checked."
      : '<span class="badge urgent">Broken</span> First broken sequence ' + esc(verify.first_broken_seq) + ": " + esc(verify.reason)}</p>
    <button class="danger" data-action="ledger-tamper" type="button">Run demo tamper check</button>
    <p class="muted small">This deliberately alters ledger entry 1. Use only in demo data, then reset the demo to restore it.</p>
  </div>
  <div class="card">
    <h2>Value received this draft</h2>
    ${rows.length ? genericTable(rows) : `<p class="muted">Draft a settlement to see per-member value.</p>`}
  </div>
  ${rotation ? `<p class="muted small">${esc(rotation)}</p>` : ""}`;
}

/* ---------- settlement ---------- */

async function settlementView() {
  const s = S.settlement;
  const vote = S.votes.payout_approval;
  const pools = s ? Object.entries(s.stage_pools || {}) : [];
  return `
  <h1>Settlement</h1>
  <p class="lead">Draft the group payout, then approve it by vote. Disputed lines pause while the rest proceed.</p>
  <div class="card">
    <div class="row">
      <button class="primary" data-action="draft-settlement" type="button">Draft settlement</button>
      <button data-action="open-payout-vote" type="button" ${s ? "" : "disabled"}>Open payout vote</button>
    </div>
    ${s ? `<p class="small">Wage run <span class="mono">${esc(s.wage_run)}</span> · status ${esc(s.status)}</p>` : ""}
  </div>
  ${s ? `
  <div class="grid">
    <div class="card">
      <h2>Stage pools</h2>
      ${pools.length ? `<table><tbody>${pools.map(([k, v]) => `<tr><td>${esc(k)}</td><td class="num">${rs(v)}</td></tr>`).join("")}</tbody></table>` : '<p class="muted">No pools.</p>'}
      ${s.unallocated_stage_pools && s.unallocated_stage_pools.length ? `<div class="banner warn">Unallocated pools: ${esc(s.unallocated_stage_pools.join(", "))}. No approved hours yet.</div>` : ""}
    </div>
    <div class="card">
      <h2>Approval</h2>
      <p class="small">${vote ? (vote.passed ? '<span class="badge ok">Payout approved by vote</span>' : "Vote open.") : "No payout vote yet."}</p>
      <button class="primary" data-action="approve-settlement" type="button" ${vote && vote.passed ? "" : "disabled"}>Approve settlement</button>
    </div>
  </div>
  <div class="card"><h2>Payout lines</h2>
    <div class="table-wrap"><table>
      <thead><tr><th>Member</th><th class="num">Gross</th><th class="num">Retention</th><th class="num">Liability</th><th class="num">Net</th><th class="num">Surplus</th><th>Status</th></tr></thead>
      <tbody>${s.payouts.map((p) => `<tr>
        <td>${esc(p.member_id)}</td><td class="num">${rs(p.gross)}</td><td class="num">${rs(p.retention)}</td>
        <td class="num">${rs(p.liability)}</td><td class="num">${rs(p.net)}</td><td class="num">${rs(p.surplus_share)}</td>
        <td>${esc(p.status)}</td></tr>`).join("")}</tbody>
    </table></div>
  </div>` : ""}
  ${boothHtml("payout_approval")}`;
}

async function paymentsView() {
  const result = await api("GET", `/api/orders/${encodeURIComponent(S.orderId)}/payouts`);
  const rows = result.payouts || [];
  const totals = result.totals || {};
  const names = {
    awaiting_approval: "Awaiting settlement approval", ready_to_pay: "Ready to pay",
    transfer_in_progress: "Transfer in progress", paid: "Marked paid", on_hold: "On hold", unpaid: "Still unpaid",
  };
  return `<h1>Worker payments</h1>
    <p class="lead">Track the amount due to each worker and update the record after an external payment is made. This screen records payment status only; it does not initiate or verify a bank transfer.</p>
    <div class="grid">${Object.entries(names).map(([key, label]) => `<div class="card"><span class="muted small">${esc(label)}</span><h2>${rs(totals[key] ?? 0)}</h2></div>`).join("")}</div>
    <div class="card"><h2>Per-worker payment status</h2>
      ${rows.length ? `<div class="table-wrap"><table><thead><tr><th>Worker</th><th>Wage run</th><th class="num">Gross</th><th class="num">Retention</th><th class="num">Liability</th><th class="num">Amount due</th><th>Status</th><th>Record next step</th></tr></thead><tbody>
      ${rows.map((p) => { const next = p.status === "approved" ? "payment_initiated" : p.status === "payment_initiated" ? "paid_confirmed" : null; const label = next === "payment_initiated" ? "Payment started" : next === "paid_confirmed" ? "Mark paid after transfer" : "—"; return `<tr><td>${esc(p.member_name)} <span class="muted small">(${esc(p.member_id)})</span></td><td>${esc(p.wage_run)}</td><td class="num">${rs(p.gross)}</td><td class="num">${rs(p.retention)}</td><td class="num">${rs(p.liability)}</td><td class="num"><strong>${rs(p.amount_due)}</strong></td><td>${esc(p.status.replace(/_/g, " "))}</td><td>${next ? `<button class="small-btn" data-action="payment-status" data-id="${esc(p.id)}" data-status="${next}" type="button">${label}</button>` : (p.status === "paused_dispute" ? "Paused for dispute" : "No action")}</td></tr>`; }).join("")}
      </tbody></table></div>` : `<p class="muted">No payout lines exist for this order yet. Record and approve work hours, lock rules, then draft and approve settlement to create the amount-due records.</p>`}
    </div><div class="banner warn">${esc(result.note || "Tracking only. Complete transfers through your chosen payment provider.")}</div>`;
}

/* ---------- views registry ---------- */

const VIEWS = {
  connect: async () => connectView(),
  quote: quoteView,
  cashflow: cashflowView,
  rules: rulesView,
  allocation: async () => allocationView(),
  today: todayView,
  buyerOrders: buyerOrdersView,
  disputes: disputesView,
  members: membersView,
  privacy: privacyView,
  quality: qualityView,
  calls: callsView,
  health: healthView,
  settlement: settlementView,
  payments: paymentsView,
};

/* ---------- actions ---------- */

async function createVote(type, reason, options = {}) {
  const body = { data: { order_id: S.orderId, type, options, reason: reason || undefined } };
  const vote = await run("Open vote", () => api("POST", "/api/votes", body));
  if (vote) {
    S.votes[type] = vote;
    toast(`Vote opened: ${type.replace(/_/g, " ")}`);
  }
  return vote;
}

async function refreshVote(type) {
  const current = S.votes[type];
  if (!current) return;
  const vote = await run("Refresh vote", () => api("GET", `/api/votes/${current.id}`));
  if (vote) S.votes[type] = { ...current, ...vote };
}

const handlers = {
  async "buyer-request-accept"(el) {
    if (!confirm("Accept this buyer proposal as a draft order? If this is a buyer counter-offer, its price will be used as the draft offer. Final group terms are still subject to review.")) return;
    const result = await run("Accept buyer request", () => api("POST",
      `/api/buyer/order-requests/${encodeURIComponent(el.dataset.id)}/decision`,
      { data: { decision: "accept" } }));
    if (result) {
      await loadOrders();
      toast("Draft order created. Review it with the group before accepting final terms.");
      go("buyerOrders");
    }
  },

  async "buyer-request-negotiate"(el) {
    const id = el.dataset.id;
    const message = document.getElementById(`buyer-negotiation-${id}`)?.value.trim() || "";
    const rawOffer = document.getElementById(`buyer-counter-${id}`)?.value.trim() || "";
    const counter = rawOffer === "" ? null : Number(rawOffer);
    if (message.length < 5) { toast("Write a clear negotiation message (at least 5 characters).", true); return; }
    if (counter !== null && (!Number.isInteger(counter) || counter < 0)) { toast("Counter-offer must be a non-negative whole number of rupees.", true); return; }
    const result = await run("Negotiate buyer request", () => api("POST",
      `/api/buyer/order-requests/${encodeURIComponent(id)}/decision`,
      { data: { decision: "negotiate", leader_message: message, counter_offer: counter } }));
    if (result) { toast("Negotiation recorded for the buyer."); go("buyerOrders"); }
  },

  async "payment-status"(el) {
    const next = el.dataset.status;
    if (next === "paid_confirmed" && !confirm("Confirm that the transfer has actually completed before marking this worker paid.")) return;
    if (next === "payment_initiated" && !confirm("Record that an external payment transfer has been initiated?")) return;
    const result = await run("Update worker payment status", () => api("POST",
      `/api/payouts/${encodeURIComponent(el.dataset.id)}/payment-status`,
      { data: { status: next } }));
    if (result) { toast(next === "paid_confirmed" ? "Worker payment marked paid." : "Payment initiation recorded."); go("payments"); }
  },
  async "privacy-filter"(el) {
    S.privacyStatus = el.dataset.status || "open";
    await go("privacy");
  },

  async "privacy-resolve"(el) {
    const id = el.dataset.id;
    const type = el.dataset.type;
    const data = { resolution: "" };
    if (type === "correction") {
      const corrections = {};
      const name = $(`#privacy-name-${CSS.escape(id)}`)?.value.trim();
      const phone = $(`#privacy-phone-${CSS.escape(id)}`)?.value.trim();
      const language = $(`#privacy-language-${CSS.escape(id)}`)?.value.trim();
      if (name) corrections.name = name;
      if (phone) corrections.phone_number = phone;
      if (language) corrections.language = language;
      if ($(`#privacy-clear-phone-${CSS.escape(id)}`)?.checked) corrections.phone_number = null;
      if (!Object.keys(corrections).length) { toast("Enter at least one corrected field.", true); return; }
      data.corrections = corrections;
      data.resolution = "Requested profile correction applied; member may review the updated account details.";
      if (!confirm("Apply the entered correction to this member profile and close the request?")) return;
    } else if (type === "erasure") {
      const basis = $(`#privacy-basis-${CSS.escape(id)}`)?.value || "";
      const rationale = $(`#privacy-rationale-${CSS.escape(id)}`)?.value.trim() || "";
      const confirmed = $(`#privacy-confirm-${CSS.escape(id)}`)?.checked;
      if (!basis || rationale.length < 10 || !confirmed) {
        toast("Choose a reviewed retention category, give a reason of at least 10 characters, and confirm partial redaction.", true); return;
      }
      data.resolution = "Partial redaction performed after leader review; remaining linked records and limits were disclosed.";
      data.confirm_retention = true;
      data.retention_basis = basis;
      data.retention_rationale = rationale;
      if (!confirm("Redact direct profile and mutable activity data? Work, financial, team, privacy-request, and historical ledger links will remain as disclosed.")) return;
    } else {
      const messages = {
        access: "Member was shown their authenticated self-service data copy and informed of its scope.",
        withdrawal: "Voice access is disabled; member was informed of data that may remain.",
        grievance: "Member received a response and the recorded follow-up path.",
      };
      data.resolution = messages[type] || "Request reviewed and response recorded.";
      if (!confirm("Record this privacy request as reviewed and close it?")) return;
    }
    const result = await run("Review privacy request", () => api("POST",
      `/api/privacy/requests/${encodeURIComponent(id)}/resolve`, { data }));
    if (result) {
      toast(result.message || "Privacy request review recorded.");
      await go("privacy");
    }
  },

  async signin() {
    const username = $("#leader-username").value.trim();
    const password = $("#leader-password").value;
    if (!username || !password) { toast("Enter your leader username and password.", true); return; }
    const res = await run("Sign in", () => api("POST", "/api/auth/dashboard-leader", { username, password }));
    $("#leader-password").value = "";
    if (res) {
      S.session = res.session_token;
      try {
        await loadOrders();
        toast("Signed in as leader.");
        go("today");
      } catch (err) {
        S.session = ""; S.orders = []; S.orderId = "";
        syncShell();
        toast(`Sign in: ${err.message}`, true);
      }
    }
  },
  async signout() {
    S.session = ""; S.orders = []; S.orderId = ""; S.order = null;
    S.voiceSession = ""; S.voiceConsentToken = ""; S.voiceMember = "";
    go("connect");
  },

  async "create-member"() {
    const name = $("#new-member-name").value.trim();
    const memberId = $("#new-member-id").value.trim();
    const teamId = $("#new-member-team").value;
    const role = $("#new-member-role").value;
    if (!name || !teamId) { toast("Enter the member’s name and choose a team.", true); return; }
    if (!confirm(`Create a ${role === "team_lead" ? "team lead" : "member"} account for ${name}? A new PIN will be shown once.`)) return;
    const result = await run("Create member", () => api("POST", "/api/members", {
      data: { order_id: S.orderId, name, member_id: memberId || undefined, team_id: teamId, role },
    }));
    if (result) { S.memberCredentialNotice = { id: result.id, pin: result.pin }; toast("Member created. Share the displayed PIN privately."); go("members"); }
  },

  async "unlock-member"(el) {
    if (!confirm(`Unlock member ${el.dataset.id}?`)) return;
    const result = await run("Unlock member", () => api("POST", `/api/members/${encodeURIComponent(el.dataset.id)}/pin/unlock`, {}));
    if (result) { toast("Member PIN lockout cleared."); go("members"); }
  },

  async "reset-member-pin"(el) {
    if (!confirm(`Generate a new PIN for member ${el.dataset.id}? The current PIN will stop working.`)) return;
    const result = await run("Reset PIN", () => api("POST", `/api/members/${encodeURIComponent(el.dataset.id)}/pin/reset`, {}));
    if (result) { S.memberCredentialNotice = { id: result.member_id, pin: result.pin }; toast("New PIN generated. Share it privately."); go("members"); }
  },

  async "dismiss-member-credentials"() {
    S.memberCredentialNotice = null;
    go("members");
  },

  async "resolve-dispute"(el) {
    const impact = el.dataset.payout === "true" ? " The related payout line will remain paused for settlement review." : "";
    if (!confirm(`Mark this dispute resolved after recording the outcome with the member?${impact}`)) return;
    const result = await run("Resolve dispute", () => api("POST", `/api/disputes/${encodeURIComponent(el.dataset.id)}/resolve`, {}));
    if (result) { toast(result.payout_review_required ? "Dispute resolved; review the paused payout in Settlement." : "Dispute resolved."); go("disputes"); }
  },

  async "toggle-test-disputes"() {
    S.includeTestDisputes = !S.includeTestDisputes;
    await go("disputes");
  },

  async "evaluate-offer"() {
    const offer = Number($("#offer").value);
    const materials = Number($("#materials").value);
    const res = await run("Evaluate", () => api("POST", `/api/orders/${S.orderId}/offer`,
      { data: { offer, materials_unit: materials } }));
    if (res) { S.evaluation = { ...res, offer, materials_unit: materials }; go("quote"); }
  },

  async "accept-offer"() {
    const ev = S.evaluation;
    if (!ev) return;
    const data = {};
    if (ev.requires_override) {
      const vote = S.votes.price_override;
      if (!vote || !vote.passed) {
        toast("A passed price-override vote is required for a below-floor offer.", true);
        return;
      }
      data.vote_id = vote.id;
    }
    data.offer = ev.offer;
    data.materials_unit = ev.materials_unit;
    const res = await run("Accept offer", () => api("POST", `/api/orders/${S.orderId}/offer/accept`, { data }));
    if (res) { toast("Offer accepted."); S.evaluation = null; go("quote"); }
  },

  async "create-vote"(el) {
    const reason = ($("#override-reason") || {}).value || "";
    if (!reason.trim()) { toast("Give a reason for the override.", true); return; }
    await createVote(el.dataset.type, reason.trim());
    go(S.view);
  },

  async "refresh-vote"(el) {
    await refreshVote(el.dataset.type);
    go(S.view);
  },

  async "booth-verify"() {
    const member = $("#booth-member").value.trim();
    const pin = $("#booth-pin").value.trim();
    if (!$("#booth-consent")?.checked) { toast("Please confirm consent before entering member details.", true); return; }
    // A failed attempt or a switch to another ID must not reuse an earlier
    // member session from this vote booth.
    S.voiceSession = "";
    S.voiceMember = "";
    S.voiceConsentToken = "";
    const consent = await run("Record consent", () => api("POST", "/voice/consent", { accepted: true, language: "en" }));
    if (!consent) return;
    S.voiceConsentToken = consent.consent_token;
    const res = await run("Verify", () => api("POST", "/voice/verify", { member_id: member, pin, consent_token: S.voiceConsentToken }, { voice: true }));
    if (res) {
      S.voiceSession = res.session_token;
      S.voiceConsentToken = "";
      S.voiceMember = member;
      S.boothMessage = "";
      toast(`Member ${member} verified.`);
      go(S.view);
    }
  },

  async "booth-decline"() {
    const result = await run("Record declined consent", () => api("POST", "/voice/consent", { accepted: false, language: "en" }));
    if (result) {
      S.voiceConsentToken = "";
      S.voiceSession = "";
      S.boothMessage = "Consent declined. No member record was accessed.";
      toast(S.boothMessage);
      go(S.view);
    }
  },

  async "voice-preview"() {
    const topic = $("#voice-topic").value;
    const language = $("#voice-language").value;
    const res = await run("Voice message", () => api("GET", `/voice/message?member_id=${encodeURIComponent(S.voiceMember)}&topic=${encodeURIComponent(topic)}&language=${encodeURIComponent(language)}`, undefined, { voice: true }));
    if (res) { S.voicePreview = res.text; go("voice"); }
  },

  async "record-quality"() {
    const sample = Number($("#quality-sample").value);
    const defects = Number($("#quality-defects").value);
    if (!Number.isInteger(sample) || !Number.isInteger(defects) || sample < 0 || defects < 0 || defects > sample) {
      toast("Enter whole-number counts with defects no greater than sample size.", true); return;
    }
    const body = { data: {
      team_id: $("#quality-team").value, day: Number($("#quality-day").value),
      sample_size: sample, defects,
      defect_tag: $("#quality-tag").value.trim() || null,
      cause_code: $("#quality-cause").value.trim() || null,
      photo_url: $("#quality-photo").value.trim() || null,
    }};
    const res = await run("Quality check", () => api("POST", "/api/quality-checks", body));
    if (res) { toast("Leader-reviewed sample recorded."); go("quality"); }
  },

  async "ledger-tamper"() {
    if (!confirm("This demo action intentionally corrupts ledger entry 1. Continue only on demo data?")) return;
    const res = await run("Demo tamper", () => api("POST", "/api/admin/tamper", { data: { seq: 1 } }));
    if (res) { toast("Demo tamper applied; refresh to see the failed integrity check."); go("fairness"); }
  },

  async "booth-cast"(el) {
    const choice = el.dataset.choice === "true";
    const res = await run("Cast vote", () => api("POST", `/api/votes/${el.dataset.vote}/cast`,
      { data: { choice } }, { voice: true }));
    if (res) {
      S.boothMessage = res.passed ? "Vote passed." : `Recorded. Quorum ${res.quorum_met ? "met" : "not yet met"}.`;
      S.voiceSession = "";
      const type = Object.keys(S.votes).find((k) => S.votes[k] && S.votes[k].id === el.dataset.vote);
      if (type) await refreshVote(type);
      go(S.view);
    }
  },

  async "leader-cast"(el) {
    const choice = el.dataset.choice === "true";
    const res = await run("Leader vote", () => api("POST", `/api/votes/${el.dataset.vote}/cast`, { data: { choice } }));
    if (res) {
      S.boothMessage = res.passed ? "Vote passed." : `Recorded. Quorum ${res.quorum_met ? "met" : "not yet met"}.`;
      await refreshVote(el.dataset.type);
      go(S.view);
    }
  },

  async "set-terms"() {
    S.cashflowTerms = $("#terms").value;
    go("cashflow");
  },

  async "propose-rules"(el) {
    const preset = el.dataset.preset;
    const res = await run("Propose rules", () => api("PUT", `/api/orders/${S.orderId}/rules`,
      { data: { rework_preset: preset } }));
    if (res) {
      S.rules = res.rules || res;
      await createVote("rules", "", { rework_preset: preset });
      go("rules");
    }
  },

  async "apply-rules"() {
    const lock = await run("Lock rules", () => api("POST", `/api/orders/${S.orderId}/rules/lock`));
    if (lock) { toast("Rules locked."); go("rules"); }
  },

  async "form-teams"() {
    const res = await run("Propose teams", () => api("POST", `/api/orders/${S.orderId}/teams/form`));
    if (res) { S.proposal = res; toast("Teams proposed."); go("allocation"); }
  },

  async "approve-teams"() {
    if (!S.proposal) return;
    const res = await run("Approve teams", () => api("POST", `/api/orders/${S.orderId}/teams/approve`,
      { data: { proposal_id: S.proposal.proposal_id } }));
    if (res) { toast("Teams approved."); S.proposal = null; go("allocation"); }
  },

  async "approve-teams-override"() {
    if (!S.proposal) return;
    const reason = $("#teams-reason").value.trim();
    if (!reason) { toast("Give a reason for the override.", true); return; }
    const teams = S.proposal.teams.map((team, index) => {
      const parseIds = (selector) => ($(selector)?.value || "").split(",").map((id) => id.trim()).filter(Boolean);
      return {
        stage: team.stage,
        team_id: team.team_id,
        members: parseIds(`[data-override-members="${index}"]`),
        bench: parseIds(`[data-override-bench="${index}"]`),
      };
    });
    if (teams.some((team) => !team.members.length)) {
      toast("Each stage needs at least one working member.", true); return;
    }
    const res = await run("Approve override", () => api("POST", `/api/orders/${S.orderId}/teams/approve`,
      { data: { proposal_id: S.proposal.proposal_id, teams, reason } }));
    if (res) { toast("Override approved and recorded."); S.proposal = null; go("allocation"); }
  },

  async "record-delivery"(el) {
    const onTime = el.dataset.onTime === "true";
    const res = await run("Record delivery", () => api("POST", `/api/orders/${S.orderId}/reliability`,
      { data: { delivered_on_time: onTime } }));
    if (res) { toast("Delivery recorded."); go("health"); }
  },

  async "publish-buyer-sample"() {
    const res = await run("Publish buyer sample", () => api("POST", `/api/orders/${S.orderId}/buyer/sample/submit`, {}));
    if (res) { toast("Sample is ready for buyer review."); go("health"); }
  },

  async "request-buyer-delivery"() {
    const res = await run("Request buyer delivery confirmation", () => api("POST", `/api/orders/${S.orderId}/buyer/delivery/request-confirmation`, {}));
    if (res) { toast("Buyer can now confirm delivery."); go("health"); }
  },

  async act(el) {
    const method = el.dataset.method;
    const path = el.dataset.path;
    const body = JSON.parse(el.dataset.body || "null");
    const res = await run("Action", () => api(method, path, body === null ? undefined : body));
    if (res) { toast("Done."); go("today"); }
  },

  async "draft-settlement"() {
    const res = await run("Draft settlement", () => api("POST", `/api/orders/${S.orderId}/settlement/draft`, {}));
    if (res) { S.settlement = res; toast("Settlement drafted."); go("settlement"); }
  },

  async "open-payout-vote"() {
    await createVote("payout_approval", "");
    go("settlement");
  },

  async "approve-settlement"() {
    const vote = S.votes.payout_approval;
    if (!vote || !vote.passed) { toast("A passed payout vote is required.", true); return; }
    const res = await run("Approve settlement", () => api("POST", `/api/orders/${S.orderId}/settlement/approve`,
      { data: { vote_id: vote.id, wage_run: S.settlement.wage_run } }));
    if (res) { toast("Settlement approved."); go("settlement"); }
  },
};

async function simulateDay() {
  const res = await run("Simulate day", () => api("POST", `/api/orders/${S.orderId}/simulate-day`, { data: { scenario: "S1" } }));
  if (res) { toast(`Advanced to day ${res.current_day ?? "next"}.`); go(S.view); }
}

async function exportReport(format) {
  if (!S.session) { toast("Sign in first.", true); return; }
  const res = await run("Export", async () => {
    const r = await fetch(`${S.base.replace(/\/$/, "")}/api/orders/${S.orderId}/report?format=${format}`, {
      headers: { "X-Sakhi-Session": S.session },
    });
    const contentType = r.headers.get("content-type") || "";
    if (contentType.includes("application/json")) {
      const data = await r.json().catch(() => ({}));
      if (data.stub) throw new Error("Report downloads are not implemented by the API yet.");
      throw new Error(data.detail || "The API did not return a downloadable report.");
    }
    if (!r.ok) throw new Error(`report ${r.status}`);
    return r.blob();
  });
  if (!res) return;
  const url = URL.createObjectURL(res);
  const a = document.createElement("a");
  a.href = url;
  a.download = `${S.orderId}.${format}`;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

/* ---------- wiring ---------- */

main.addEventListener("click", (event) => {
  const el = event.target.closest("[data-action]");
  if (!el || el.disabled) return;
  const fn = handlers[el.dataset.action];
  if (fn) fn(el);
});

document.querySelectorAll("[data-nav]").forEach((btn) => {
  btn.addEventListener("click", () => go(btn.dataset.nav));
});
$("#order-picker").addEventListener("change", async (event) => {
  const nextOrder = event.target.value;
  if (!nextOrder || nextOrder === S.orderId) return;
  S.orderId = nextOrder;
  S.order = null;
  S.evaluation = null; S.proposal = null; S.settlement = null; S.rules = null;
  S.memberCredentialNotice = null;
  S.votes = { price_override: null, rules: null, payout_approval: null };
  try {
    S.order = await api("GET", `/api/orders/${encodeURIComponent(S.orderId)}`);
    syncShell();
    await go(S.view === "connect" ? "today" : S.view);
  } catch (err) {
    toast(`Select order: ${err.message}`, true);
  }
});
$("#btn-refresh").addEventListener("click", () => go(S.view));
$("#btn-simulate").addEventListener("click", simulateDay);
$("#btn-export-xlsx").addEventListener("click", () => exportReport("xlsx"));
$("#btn-export-pdf").addEventListener("click", () => exportReport("pdf"));
$("#btn-signout").addEventListener("click", () => handlers.signout());
main.addEventListener("keydown", (event) => {
  if (event.key === "Enter" && event.target.id === "leader-password") handlers.signin();
});

go("connect");
