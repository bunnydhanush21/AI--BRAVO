// AI Bravo Pro Dashboard — app.js
// Live SocketIO + TradingView + Interactive controls

const socket = io();
let tvWidget = null;
let activityItems = [];

// ════════════════════════════════════
// TRADINGVIEW WIDGET
// ════════════════════════════════════
function initChart(symbol) {
  if (tvWidget) { try { tvWidget.remove(); } catch(e){} tvWidget = null; }
  tvWidget = new TradingView.widget({
    autosize: true,
    symbol: symbol,
    interval: "5",
    timezone: "Etc/UTC",
    theme: "dark",
    style: "1",
    locale: "en",
    backgroundColor: "rgba(11,13,20,1)",
    gridColor: "rgba(255,255,255,0.04)",
    hide_top_toolbar: false,
    hide_legend: false,
    save_image: false,
    container_id: "tv_chart_container",
    studies: ["Volume@tv-basicstudies", "MACD@tv-basicstudies", "RSI@tv-basicstudies"]
  });
}
function switchSymbol(sym) { initChart(sym); }
initChart("FX:EURUSD");

// ════════════════════════════════════
// SOCKET.IO — Live push from server
// ════════════════════════════════════
socket.on("connect", () => {
  addActivity("🔌 Connected to AI Bravo server");
});
socket.on("disconnect", () => {
  addActivity("⚠️ Lost server connection — reconnecting…");
  setMT5Status(false);
});
socket.on("state_update", (state) => {
  render(state);
});
socket.on("toast", (data) => {
  showToast(data.msg, data.type);
});

// ════════════════════════════════════
// RENDERING
// ════════════════════════════════════
function render(state) {
  if (!state) return;
  renderBridgeStatus(state.bridge_connected);
  renderAgentStatus(state.agent_running, state.cycle, state.risk);
  renderHeader(state);
  renderRisk(state.risk);
  renderPositions(state.user_state);
  renderLatency(state.latency);
  renderActivity(state.activity);
  document.getElementById("last-update").textContent = "Updated " + new Date().toLocaleTimeString();
}

function renderBridgeStatus(connected) {
  const icon = document.getElementById("mt5-icon");
  const val  = document.getElementById("mt5-status");
  const guide = document.getElementById("bridge-guide");
  if (connected) {
    icon.textContent = "🟢";
    val.textContent = "Live";
    val.className = "conn-value ok";
    guide.classList.remove("visible");
  } else {
    icon.textContent = "🔴";
    val.textContent = "Waiting for EA…";
    val.className = "conn-value";
    guide.classList.add("visible");
  }
}

function renderAgentStatus(running, cycle, risk) {
  const dot  = document.getElementById("agent-dot");
  const txt  = document.getElementById("agent-status-text");
  const badge = document.getElementById("cycle-badge");
  const card = document.getElementById("agent-card");

  badge.textContent = "C" + (cycle || 0);

  const halted = risk && risk.trading_halted;
  if (halted) {
    dot.className = "agent-dot halted";
    txt.textContent = "⛔ Halted: " + (risk.halt_reason || "Risk limit");
    card.style.borderColor = "rgba(242,54,69,0.35)";
  } else if (running) {
    dot.className = "agent-dot active";
    txt.textContent = "Live Trading";
    card.style.borderColor = "rgba(8,153,129,0.35)";
  } else {
    dot.className = "agent-dot";
    txt.textContent = "Standby";
    card.style.borderColor = "";
  }
}

function renderHeader(state) {
  const us   = state.user_state || {};
  const risk = state.risk || {};
  const acc  = state.account || {};

  setEl("hdr-balance", fmt(us.balance || acc.balance || 0));
  setEl("hdr-equity",  fmt(us.total_value || acc.equity || 0));

  const pnl = risk.daily_pnl || 0;
  const pnlEl = document.getElementById("hdr-pnl");
  pnlEl.textContent = (pnl >= 0 ? "+" : "") + fmtUsd(pnl);
  pnlEl.style.color = pnl >= 0 ? "var(--green)" : "var(--red)";

  setEl("hdr-risk", risk.status || "—");
  const ddPct = risk.total_drawdown_pct || 0;
  const ddEl = document.getElementById("hdr-dd");
  ddEl.textContent = ddPct.toFixed(2) + "%";
  ddEl.style.color = ddPct > 7 ? "var(--red)" : ddPct > 4 ? "var(--amber)" : "var(--text)";
}

function renderRisk(risk) {
  if (!risk) return;

  // Daily loss gauge (5% = 100%)
  const dailyPct = Math.abs(Math.min(risk.daily_pnl_pct || 0, 0));
  const dailyUsage = Math.min(dailyPct / 5 * 100, 100);
  const dailyBar = document.getElementById("gauge-daily");
  dailyBar.style.width = dailyUsage + "%";
  dailyBar.style.background = dailyUsage > 80 ? "var(--red)" : dailyUsage > 50 ? "var(--amber)" : "var(--green)";
  document.getElementById("g-daily-pct").textContent = dailyPct.toFixed(2) + "%";
  document.getElementById("g-daily-rem").textContent = "$" + fmtNum(risk.daily_limit_remaining || 0) + " remaining";

  // Drawdown gauge (10% = 100%)
  const ddPct = risk.total_drawdown_pct || 0;
  const ddUsage = Math.min(ddPct / 10 * 100, 100);
  const ddBar = document.getElementById("gauge-dd");
  ddBar.style.width = ddUsage + "%";
  ddBar.style.background = ddUsage > 80 ? "var(--red)" : ddUsage > 50 ? "var(--amber)" : "var(--blue)";
  document.getElementById("g-dd-pct").textContent = ddPct.toFixed(2) + "%";
  document.getElementById("g-dd-rem").textContent = "$" + fmtNum(risk.dd_buffer_usd || 0) + " buffer";

  document.getElementById("g-trades").textContent = risk.trades_today || 0;
}

function renderPositions(userState) {
  const positions = (userState && userState.positions) || [];
  const tbody = document.getElementById("pos-tbody");
  const countEl = document.getElementById("pos-count");
  countEl.textContent = positions.length + " open";

  if (positions.length === 0) {
    tbody.innerHTML = `<tr class="empty-row"><td colspan="8">No open positions — AI is hunting the market 🎯</td></tr>`;
    return;
  }

  tbody.innerHTML = positions.map(p => {
    const symbol = p.symbol || p.coin || "—";
    const size   = p.size || p.szi || p.volume || 0;
    const pnl    = p.pnl || p.profit || 0;
    const entryPx = p.entryPx || p.open_price || 0;
    const currentPx = p.currentPx || p.current_price || 0;
    const sl = p.sl || 0;
    const tp = p.tp || 0;
    const isLong = size > 0;
    const dirClass = isLong ? "badge-long" : "badge-short";
    const dirLabel = isLong ? "LONG" : "SHORT";
    const pnlClass = pnl >= 0 ? "pnl-pos" : "pnl-neg";

    return `<tr>
      <td><strong>${symbol}</strong></td>
      <td><span class="badge ${dirClass}">${dirLabel}</span></td>
      <td class="mono">${Math.abs(size).toFixed(2)}</td>
      <td class="mono">${entryPx ? entryPx.toFixed(5) : "—"}</td>
      <td class="mono">${currentPx ? currentPx.toFixed(5) : "—"}</td>
      <td class="${pnlClass}">${pnl >= 0 ? "+" : ""}$${fmtNum(pnl)}</td>
      <td class="mono" style="font-size:.72rem;color:var(--muted)">
        SL: ${sl ? sl.toFixed(5) : "—"}<br>TP: ${tp ? tp.toFixed(5) : "—"}
      </td>
      <td><button class="close-pos-btn" onclick="closeAll()">Close</button></td>
    </tr>`;
  }).join("");
}

function renderLatency(lat) {
  if (!lat) return;
  const di = lat.data_ingest;
  const sg = lat.signal_gen;
  const ex = lat.execution;
  if (di) setEl("lat-data",   di.avg_us ? di.avg_us.toFixed(0) + "µs" : "—");
  if (sg) setEl("lat-signal", sg.avg_us ? sg.avg_us.toFixed(0) + "µs" : "—");
  if (ex) setEl("lat-exec",   ex.avg_us ? ex.avg_us.toFixed(0) + "µs" : "—");
}

function renderActivity(items) {
  if (!items || !items.length) return;
  const list = document.getElementById("activity-list");
  // Only re-render if new items
  if (JSON.stringify(items) === JSON.stringify(activityItems)) return;
  activityItems = items;
  list.innerHTML = items.map(i => `<li>${i}</li>`).join("");
}

// ════════════════════════════════════
// ACTIONS
// ════════════════════════════════════
function controlAgent(action) {
  fetch("/api/control", {
    method: "POST",
    headers: {"Content-Type": "application/json"},
    body: JSON.stringify({action})
  }).then(r => r.json()).then(d => {
    showToast(d.status === "ok" ? `Agent ${action === "START" ? "started ✅" : "stopped ⏹"}` : (d.message || "Error"), d.status === "ok" ? "ok" : "warn");
    addActivity(`${action === "START" ? "▶" : "⏹"} Agent ${action.toLowerCase()}ed manually`);
  });
}

function closeAll() {
  if (!confirm("Close ALL open positions?")) return;
  fetch("/api/order", {
    method: "POST",
    headers: {"Content-Type": "application/json"},
    body: JSON.stringify({action: "CLOSE_ALL"})
  }).then(r => r.json()).then(d => {
    showToast(d.status === "ok" ? "Closing all positions…" : (d.message || "Error"), d.status === "ok" ? "warn" : "warn");
    addActivity("🔴 Close All Positions triggered");
  });
}

function clearActivity() {
  activityItems = [];
  document.getElementById("activity-list").innerHTML = "";
}

// ════════════════════════════════════
// UTILS
// ════════════════════════════════════
function fmt(n)    { return "$" + fmtNum(n); }
function fmtUsd(n) { return "$" + fmtNum(n); }
function fmtNum(n) { return Number(n).toLocaleString(undefined, {minimumFractionDigits:2, maximumFractionDigits:2}); }
function setEl(id, val) { const el = document.getElementById(id); if(el) el.textContent = val; }

function addActivity(msg) {
  const list = document.getElementById("activity-list");
  const li = document.createElement("li");
  li.textContent = new Date().toLocaleTimeString() + " — " + msg;
  list.prepend(li);
}

function showToast(msg, type = "info") {
  const c = document.getElementById("toast-container");
  const t = document.createElement("div");
  t.className = `toast toast-${type}`;
  t.textContent = msg;
  c.appendChild(t);
  setTimeout(() => t.remove(), 4000);
}

function setMT5Status(ok) {
  renderBridgeStatus(ok);
}

// Fallback polling if socket disconnects
setInterval(() => {
  if (!socket.connected) {
    fetch("/api/state").then(r => r.json()).then(render).catch(()=>{});
  }
}, 3000);
