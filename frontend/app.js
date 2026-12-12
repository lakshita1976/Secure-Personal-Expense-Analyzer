const API = "";  // same origin as the Flask server

// send the user to the login page if the session has expired
const _fetch = window.fetch;
window.fetch = async (...args) => {
  const res = await _fetch(...args);
  if (res.status === 401) location.href = "/login";
  return res;
};

(async () => {
  const me = await (await fetch("/api/me")).json();
  isAdmin = me.role === "admin";
  if (isAdmin) {
    document.getElementById("ownerFilter").hidden = false;
    document.querySelector(".owner-col").hidden = false;
    renderRows();
  }
  document.getElementById("userName").textContent = `${me.name} · ${me.email}${me.role === "admin" ? " (admin)" : ""}`;
})();
document.getElementById("logoutBtn").onclick = () => { location.href = "/logout"; };
const rupee = n => "₹" + Number(n || 0).toLocaleString("en-IN", {maximumFractionDigits: 2});
const charts = {};
const palette = ["#0E7C7B", "#16324F", "#E09F3E", "#9E2A2B", "#540B0E", "#6C8EAD", "#3A7D44", "#8E7DBE"];
let expenses = [];
let isAdmin = false;

document.querySelectorAll(".tab").forEach(t => t.onclick = () => {
  document.querySelectorAll(".tab, .panel").forEach(e => e.classList.remove("active"));
  t.classList.add("active");
  document.getElementById(t.dataset.tab).classList.add("active");
});

function stat(label, value) { return `<div class="stat"><span>${label}</span><b>${value}</b></div>`; }

function drawChart(id, type, labels, data, label) {
  if (charts[id]) charts[id].destroy();
  charts[id] = new Chart(document.getElementById(id), {
    type, data: {labels, datasets: [{label, data, backgroundColor: type === "line" ? "#0E7C7B33" : palette,
      borderColor: type === "line" ? "#0E7C7B" : "#fff", fill: type === "line", tension: .3}]},
    options: {plugins: {legend: {display: type === "doughnut" || type === "pie"}}}
  });
}

async function loadDashboard() {
  const a = await (await fetch(API + "/api/analytics")).json();
  const s = a.summary;
  document.getElementById("stats").innerHTML =
    stat("Total expense", rupee(s.total_expense)) + stat("Total records", s.total_records) +
    stat("Maximum expense", rupee(s.max_expense)) + stat("Minimum expense", rupee(s.min_expense)) +
    stat("Average expense", rupee(s.average_expense));
  drawChart("catChart", "doughnut", a.category.map(r => r.category), a.category.map(r => r.total), "₹");
  drawChart("dailyChart", "line", a.daily.map(r => r.date), a.daily.map(r => r.total), "Daily total ₹");
  drawChart("cityChart", "bar", a.city.map(r => r.city), a.city.map(r => r.total), "₹");
  drawChart("payChart", "pie", a.payment.map(r => r.payment_method), a.payment.map(r => r.usage_count), "Count");
  const ins = await (await fetch(API + "/api/insights")).json();
  document.getElementById("insights").innerHTML = ins.map(i => `<li>${i}</li>`).join("");
}

function renderRows() {
  const q = document.getElementById("search").value.toLowerCase();
  const owner = document.getElementById("ownerFilter").value;
  const rows = expenses.filter(e => Object.values(e).join(" ").toLowerCase().includes(q)
    && (!owner || e.owner === owner));
  document.getElementById("rows").innerHTML = rows.length ? rows.map((e, i) => `<tr><td>${i + 1}</td>
    <td>${e.expense_id}</td><td>${e.date}</td><td>${e.category}</td><td>${rupee(e.amount)}</td>
    <td>${e.payment_method}</td><td>${e.city || ""}</td><td>${e.note || ""}</td>${isAdmin ? `<td>${e.owner || ""}</td>` : ""}
    <td><button class="del" data-id="${e.expense_id}">Delete</button></td></tr>`).join("")
    : `<tr><td colspan="10">No records match. Add an expense to get started.</td></tr>`;
  document.querySelectorAll(".del").forEach(b => b.onclick = async () => {
    if (!window.confirm(`Delete ${b.dataset.id}?`)) return;
    await fetch(`${API}/api/expenses/${b.dataset.id}`, {method: "DELETE"});
    refresh();
  });
}

async function loadRecords() {
  expenses = await (await fetch(API + "/api/expenses")).json();
  const sel = document.getElementById("ownerFilter"), keep = sel.value;
  const owners = [...new Set(expenses.map(e => e.owner).filter(Boolean))];
  sel.innerHTML = `<option value="">All users</option>` + owners.map(o => `<option>${o}</option>`).join("");
  sel.value = owners.includes(keep) ? keep : "";
  renderRows();
}

async function loadML() {
  const m = await (await fetch(API + "/api/ml")).json();
  document.getElementById("mlStats").innerHTML =
    stat("Predicted next month", rupee(m.prediction.predicted_next_month)) +
    stat("Average daily expense", rupee(m.features.average_daily_expense)) +
    stat("Normal", m.summary.Normal) + stat("Warning", m.summary.Warning) + stat("Anomaly", m.summary.Anomaly);
  document.getElementById("mlRows").innerHTML = m.transactions.map(t => `<tr><td>${t.expense_id}</td>
    <td>${t.date}</td><td>${t.category}</td><td>${rupee(t.amount)}</td><td>${t.deviation}×</td>
    <td>${t.level}</td><td><span class="badge ${t.status}">${t.status}</span></td></tr>`).join("");
}

document.getElementById("search").oninput = renderRows;
document.getElementById("ownerFilter").onchange = renderRows;
document.getElementById("refreshBtn").onclick = () => refresh();
// reload data when you come back to this tab, and every 30 seconds
document.addEventListener("visibilitychange", () => { if (!document.hidden) refresh(); });
setInterval(refresh, 30000);

document.getElementById("csvBtn").onclick = () => {
  const cols = ["expense_id", "date", "category", "subcategory", "amount", "payment_method", "city", "note"];
  const csv = [cols.join(","), ...expenses.map(e => cols.map(c => `"${e[c] ?? ""}"`).join(","))].join("\n");
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([csv], {type: "text/csv"}));
  a.download = "expenses.csv"; a.click();
};

document.getElementById("expenseForm").onsubmit = async ev => {
  ev.preventDefault();
  const body = Object.fromEntries(new FormData(ev.target));
  body.amount = Number(body.amount);
  const res = await fetch(API + "/expense", {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(body)});
  const out = await res.json();
  const msg = document.getElementById("formMsg");
  msg.style.color = res.ok ? "var(--good)" : "var(--bad)";
  msg.textContent = res.ok ? out : out.errors.join(", ");
  if (res.ok) { ev.target.reset(); refresh(); }
};

function refresh() { loadDashboard(); loadRecords(); loadML(); }
document.querySelector('[name=date]').valueAsDate = new Date();
refresh();
