/**
 * app.js — BehaviorLens Frontend Logic
 * Connects to Flask API, renders chart and analysis output
 */

const API_BASE = "http://localhost:5000";

// ── State ─────────────────────────────────────────────────────────────────────

let selectedUserId = null;
let riskChart = null;

// ── Boot ──────────────────────────────────────────────────────────────────────

document.addEventListener("DOMContentLoaded", async () => {
  await loadUsers();
  document.getElementById("analyze-btn").addEventListener("click", runAnalysis);
});

// ── Load User List ────────────────────────────────────────────────────────────

async function loadUsers() {
  try {
    const res = await fetch(`${API_BASE}/users`);
    const data = await res.json();
    renderUserButtons(data.users);
  } catch (err) {
    document.getElementById("user-buttons").innerHTML =
      `<div style="color:#f43f5e;font-size:0.8rem;font-family:monospace">
         ⚠ Could not connect to backend.<br>
         Make sure Flask is running: <code>python app.py</code>
       </div>`;
  }
}

function renderUserButtons(users) {
  const container = document.getElementById("user-buttons");
  container.innerHTML = "";

  users.forEach(user => {
    const btn = document.createElement("button");
    btn.className = "user-btn";
    btn.textContent = user.label;
    btn.dataset.userId = user.id;
    btn.addEventListener("click", () => selectUser(user.id, btn));
    container.appendChild(btn);
  });
}

function selectUser(userId, btnEl) {
  selectedUserId = userId;

  // Update button states
  document.querySelectorAll(".user-btn").forEach(b => b.classList.remove("active"));
  btnEl.classList.add("active");

  // Enable analyze button
  const analyzeBtn = document.getElementById("analyze-btn");
  analyzeBtn.disabled = false;
  document.getElementById("btn-label").textContent = "Run Analysis";

  // Clear previous results
  resetOutputs();
}

// ── Run Analysis ──────────────────────────────────────────────────────────────

async function runAnalysis() {
  if (!selectedUserId) return;

  setLoading(true);

  try {
    const res = await fetch(`${API_BASE}/analyze`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ user_id: selectedUserId })
    });

    if (!res.ok) {
      const err = await res.json();
      throw new Error(err.error || "Unknown error from API");
    }

    const data = await res.json();
    renderResults(data);

  } catch (err) {
    alert(`Analysis failed: ${err.message}`);
  } finally {
    setLoading(false);
  }
}

// ── Render Results ────────────────────────────────────────────────────────────

function renderResults(data) {
  renderPostTimeline(data.timeline);
  renderRiskChart(data.days, data.risk_scores, data.timeline);
  renderAnalysisPanel(data);
}

// ── Post Timeline ─────────────────────────────────────────────────────────────

function renderPostTimeline(timeline) {
  const list = document.getElementById("post-list");
  list.innerHTML = "";

  timeline.forEach((item, idx) => {
    const riskClass = riskClass_(item.risk_score);
    const isEscalation = item.is_escalation_point;

    const div = document.createElement("div");
    div.className = `post-item risk-${riskClass}${isEscalation ? " escalation-point" : ""}`;
    div.style.animationDelay = `${idx * 60}ms`;

    div.innerHTML = `
      <div class="post-header">
        <span class="post-day">DAY ${item.day}</span>
        <span class="post-risk-chip ${riskClass}">RISK ${item.risk_score}</span>
      </div>
      <p class="post-text">${escapeHTML(item.text)}</p>
      ${item.signals.length ? `
        <div class="post-signals">
          ${item.signals.map(s => `<span class="signal-mini">${s}</span>`).join("")}
        </div>` : ""}
      ${isEscalation ? `<div class="escalation-flag">▲ ESCALATION POINT</div>` : ""}
    `;

    list.appendChild(div);
  });
}

// ── Risk Chart ────────────────────────────────────────────────────────────────

function renderRiskChart(days, scores, timeline) {
  document.getElementById("chart-empty").style.display = "none";

  // Compute gradient zone backgrounds
  const ctx = document.getElementById("riskChart").getContext("2d");

  // Destroy old chart if exists
  if (riskChart) riskChart.destroy();

  // Colors per point
  const pointColors = scores.map(s => riskColorFor(s));
  const escalationIdx = timeline.findIndex(t => t.is_escalation_point);

  // Build gradient fill
  const gradient = ctx.createLinearGradient(0, 0, 0, 220);
  gradient.addColorStop(0,   "rgba(244,63,94,0.3)");
  gradient.addColorStop(0.5, "rgba(245,158,11,0.15)");
  gradient.addColorStop(1,   "rgba(52,211,153,0.05)");

  riskChart = new Chart(ctx, {
    type: "line",
    data: {
      labels: days.map(d => `Day ${d}`),
      datasets: [{
        label: "Risk Score",
        data: scores,
        fill: true,
        backgroundColor: gradient,
        borderColor: "#e8a020",
        borderWidth: 2,
        pointBackgroundColor: pointColors,
        pointBorderColor: pointColors,
        pointRadius: scores.map((_, i) => i === escalationIdx ? 8 : 5),
        pointHoverRadius: 8,
        tension: 0.35,
        segment: {
          borderColor: ctx => {
            const val = ctx.p1.parsed.y;
            return riskColorFor(val);
          }
        }
      }]
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      animation: { duration: 800, easing: "easeInOutQuart" },
      scales: {
        y: {
          min: 0, max: 100,
          grid: { color: "rgba(30,45,61,0.8)" },
          ticks: {
            color: "#3d5268",
            font: { family: "Space Mono", size: 10 },
            callback: v => v
          },
          border: { color: "transparent" }
        },
        x: {
          grid: { color: "rgba(30,45,61,0.5)" },
          ticks: {
            color: "#3d5268",
            font: { family: "Space Mono", size: 10 }
          },
          border: { color: "transparent" }
        }
      },
      plugins: {
        legend: { display: false },
        tooltip: {
          backgroundColor: "#0d1117",
          borderColor: "#1e2d3d",
          borderWidth: 1,
          titleColor: "#e8a020",
          bodyColor: "#7a96b0",
          titleFont: { family: "Space Mono", size: 11 },
          bodyFont: { family: "DM Sans", size: 12 },
          callbacks: {
            title: items => `Day ${days[items[0].dataIndex]}`,
            label: item => ` Risk Score: ${item.raw}`,
            afterLabel: item => {
              const sigs = timeline[item.dataIndex].signals;
              return sigs.length ? `  Signals: ${sigs.join(", ")}` : "";
            }
          }
        },
        annotation: {}
      }
    }
  });

  // Draw escalation vertical line manually via plugin
  if (escalationIdx >= 0) {
    riskChart.options.plugins.annotation = {
      annotations: {
        escalationLine: {
          type: "line",
          xMin: escalationIdx,
          xMax: escalationIdx,
          borderColor: "rgba(244,63,94,0.5)",
          borderWidth: 1.5,
          borderDash: [4, 4],
          label: {
            enabled: true,
            content: "▲ ESCALATION",
            position: "start",
            color: "#f43f5e",
            font: { family: "Space Mono", size: 9 },
            backgroundColor: "transparent",
            yAdjust: -10
          }
        }
      }
    };
  }
}

// ── Analysis Panel ────────────────────────────────────────────────────────────

function renderAnalysisPanel(data) {
  // Show output section
  document.getElementById("analysis-empty").classList.add("hidden");
  document.getElementById("analysis-output").classList.remove("hidden");

  // Overall risk badge
  const badge = document.getElementById("overall-badge");
  badge.textContent = `${data.overall_risk} RISK`;
  badge.className = `risk-badge ${data.overall_risk.toLowerCase()}`;

  // Escalation alert
  const alert_ = document.getElementById("escalation-alert");
  if (data.escalation_point) {
    const ep = data.escalation_point;
    const day = data.timeline[ep.index]?.day;
    document.getElementById("escalation-desc").textContent =
      ` Risk jumped by ${ep.delta} points near Day ${day}.`;
    alert_.classList.remove("hidden");
  } else {
    alert_.classList.add("hidden");
  }

  // Signal tags
  const tagRow = document.getElementById("signal-tags");
  tagRow.innerHTML = "";
  if (data.signals_summary.length === 0) {
    tagRow.innerHTML = `<span style="color:var(--risk-low);font-family:monospace;font-size:0.72rem">No significant signals detected</span>`;
  } else {
    data.signals_summary.forEach((sig, i) => {
      const tag = document.createElement("span");
      tag.className = "signal-tag";
      tag.style.animationDelay = `${i * 80}ms`;
      tag.textContent = sig;
      tagRow.appendChild(tag);
    });
  }

  // Explanation
  document.getElementById("explanation-text").textContent = data.explanation;

  // Intervention
  const ivl = data.intervention;
  const levelEl = document.getElementById("intervention-level");
  levelEl.textContent = `INTERVENTION: ${ivl.level}`;
  levelEl.className = `intervention-level ${ivl.color}`;

  const actList = document.getElementById("intervention-actions");
  actList.innerHTML = ivl.actions.map(a => `<li>${a}</li>`).join("");
}

// ── Helpers ───────────────────────────────────────────────────────────────────

function riskClass_(score) {
  if (score >= 60) return "high";
  if (score >= 35) return "medium";
  return "low";
}

function riskColorFor(score) {
  if (score >= 60) return "#f43f5e";
  if (score >= 35) return "#f59e0b";
  return "#34d399";
}

function setLoading(loading) {
  const btn     = document.getElementById("analyze-btn");
  const label   = document.getElementById("btn-label");
  const spinner = document.getElementById("btn-spinner");

  btn.disabled = loading;
  label.textContent = loading ? "Analyzing…" : "Run Analysis";
  spinner.classList.toggle("hidden", !loading);
}

function resetOutputs() {
  document.getElementById("post-list").innerHTML =
    `<div class="empty-state">Post timeline will appear here after analysis.</div>`;
  document.getElementById("analysis-empty").classList.remove("hidden");
  document.getElementById("analysis-output").classList.add("hidden");
  document.getElementById("overall-badge").className = "risk-badge hidden";
  document.getElementById("chart-empty").style.display = "flex";
  if (riskChart) { riskChart.destroy(); riskChart = null; }
}

function escapeHTML(str) {
  const div = document.createElement("div");
  div.appendChild(document.createTextNode(str));
  return div.innerHTML;
}
