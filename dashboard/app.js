const state = { from: "2010-12-01", to: "2011-12-09", month: "All", country: "All", cross: null, search: "", sortKey: "invoice_date", sortDir: 1 };
let rows = [];
let insights = {};

function money(value) { return "£" + Math.round(value).toLocaleString(); }
function pct(value) { return (value * 100).toFixed(1) + "%"; }
function theme() {
  const saved = localStorage.getItem("retail-theme") || "light";
  document.documentElement.setAttribute("data-theme", saved);
  const button = document.getElementById("theme");
  if (button) button.textContent = saved === "dark" ? "Light mode" : "Dark mode";
}
function fillSelect(id, values) {
  const el = document.getElementById(id);
  if (!el) return;
  el.innerHTML = ["All", ...values].map((value) => `<option>${value}</option>`).join("");
}
function filtered() {
  return rows.filter((row) => {
    if (row.invoice_date < state.from || row.invoice_date > state.to) return false;
    if (state.month !== "All" && row.month !== state.month) return false;
    if (state.country !== "All" && row.country !== state.country) return false;
    if (state.cross && String(row[state.cross.field]) !== String(state.cross.value)) return false;
    if (state.search && !`${row.InvoiceNo} ${row.country}`.toLowerCase().includes(state.search)) return false;
    return true;
  });
}
function sum(list, key) { return list.reduce((total, row) => total + row[key], 0); }
function renderKpis(list) {
  const host = document.getElementById("kpis");
  if (!host) return;
  const revenue = sum(list, "revenue");
  const nov = rows.filter((row) => row.month === "2011-11" && (state.country === "All" || row.country === state.country));
  const oct = rows.filter((row) => row.month === "2011-10" && (state.country === "All" || row.country === state.country));
  const change = sum(oct, "revenue") ? sum(nov, "revenue") / sum(oct, "revenue") - 1 : 0;
  const sign = change >= 0 ? "+" : "";
  const items = [
    ["Revenue", money(revenue), { text: `Nov vs Oct ${sign}${(change * 100).toFixed(1)}%`, down: change < 0 }],
    ["Invoices", list.length.toLocaleString(), { text: "Paid invoices only", down: false }],
    ["Average invoice", list.length ? money(revenue / list.length) : "£0", { text: `${sum(list, "units").toLocaleString()} units`, down: false }],
    ["UK share", pct(revenue ? sum(list.filter((row) => row.country === "United Kingdom"), "revenue") / revenue : 0), { text: "Share of filtered revenue", down: false }],
  ];
  host.innerHTML = items.map(([label, value, delta]) => `<article class="card kpi"><div class="label">${label}</div><div class="value">${value}</div><div class="delta ${delta.down ? "down" : ""}">${delta.text}</div></article>`).join("");
}
function plot(id, data, layout) {
  const node = document.getElementById(id);
  if (!node || !window.Plotly) return;
  const dark = document.documentElement.getAttribute("data-theme") === "dark";
  Plotly.react(node, data, { paper_bgcolor: "rgba(0,0,0,0)", plot_bgcolor: "rgba(0,0,0,0)", font: { color: dark ? "#f8eef0" : "#2a1216", family: "Segoe UI" }, margin: { t: 36, r: 16, b: 80, l: 64 }, ...layout }, { displayModeBar: false, responsive: true });
  if (!node.dataset.bound) {
    node.dataset.bound = "1";
    node.on("plotly_click", (event) => {
      const point = event.points && event.points[0];
      if (!point || !node.dataset.field) return;
      const value = node.dataset.axis === "x" ? point.x : point.y;
      if (state.cross && state.cross.field === node.dataset.field && String(state.cross.value) === String(value)) state.cross = null;
      else state.cross = { field: node.dataset.field, value };
      render();
    });
  }
}
function renderCharts(list) {
  const monthNode = document.getElementById("monthChart");
  if (monthNode) {
    const months = [...new Set(rows.map((row) => row.month))].sort();
    monthNode.dataset.field = "month";
    monthNode.dataset.axis = "x";
    plot("monthChart", [{ type: "bar", x: months, y: months.map((month) => sum(list.filter((row) => row.month === month), "revenue")), marker: { color: "#7A1F2B" }, hovertemplate: "%{x}<br>£%{y:,.0f}<extra></extra>" }], { title: "Revenue by month" });
  }
  const countryNode = document.getElementById("countryChart");
  if (countryNode) {
    const map = new Map();
    list.forEach((row) => map.set(row.country, (map.get(row.country) || 0) + row.revenue));
    const top = [...map.entries()].sort((a, b) => b[1] - a[1]).slice(0, 8).reverse();
    countryNode.dataset.field = "country";
    countryNode.dataset.axis = "y";
    plot("countryChart", [{ type: "bar", orientation: "h", y: top.map((item) => item[0]), x: top.map((item) => item[1]), marker: { color: "#C2410C" }, hovertemplate: "%{y}<br>£%{x:,.0f}<extra></extra>" }], { title: "Revenue by country", margin: { t: 36, r: 16, b: 48, l: 130 } });
  }
  const customerNode = document.getElementById("customerChart");
  if (customerNode) {
    customerNode.dataset.field = "known_customer";
    customerNode.dataset.axis = "x";
    plot("customerChart", [{ type: "bar", x: ["known", "unknown"], y: ["known", "unknown"].map((key) => sum(list.filter((row) => row.known_customer === key), "revenue")), marker: { color: "#1D4E89" }, hovertemplate: "%{x}<br>£%{y:,.0f}<extra></extra>" }], { title: "Revenue by customer record" });
  }
  const aovNode = document.getElementById("aovChart");
  if (aovNode) {
    const map = new Map();
    list.forEach((row) => {
      const item = map.get(row.country) || { revenue: 0, n: 0 };
      item.revenue += row.revenue; item.n += 1; map.set(row.country, item);
    });
    const top = [...map.entries()].map(([key, item]) => ({ key, aov: item.revenue / item.n, n: item.n })).sort((a, b) => b.aov - a.aov).slice(0, 8);
    aovNode.dataset.field = "country";
    aovNode.dataset.axis = "x";
    plot("aovChart", [{ type: "bar", x: top.map((item) => item.key), y: top.map((item) => item.aov), marker: { color: "#7A1F2B" }, customdata: top.map((item) => item.n), hovertemplate: "%{x}<br>£%{y:,.0f}<br>%{customdata} invoices<extra></extra>" }], { title: "Average invoice by country" });
  }
  const unitsNode = document.getElementById("unitsChart");
  if (unitsNode) {
    const months = [...new Set(rows.map((row) => row.month))].sort();
    unitsNode.dataset.field = "month";
    unitsNode.dataset.axis = "x";
    plot("unitsChart", [{ type: "bar", x: months, y: months.map((month) => sum(list.filter((row) => row.month === month), "units")), marker: { color: "#0F6E56" }, hovertemplate: "%{x}<br>%{y:,} units<extra></extra>" }], { title: "Units by month" });
  }
}
function renderInsights() {
  const host = document.getElementById("insights");
  if (!host) return;
  host.innerHTML = `<h2>Key insights</h2>
    <p>Paid invoices total ${money(insights.revenue)} across ${insights.invoices.toLocaleString()} invoices. The average invoice is ${money(insights.aov)}.</p>
    <p>The United Kingdom is ${pct(insights.uk_share)} of revenue. November 2011 revenue was ${pct(insights.nov_vs_oct)} above October 2011. December stops on 9 December.</p>
    <p>${insights.repeat_customers.toLocaleString()} of ${insights.customers.toLocaleString()} identified customers ordered more than once. That is ${pct(insights.repeat_share)}.</p>
    <p>Return lines reduce the ledger by ${money(Math.abs(insights.return_value))}. A model using the first order only reached a holdout ROC-AUC of ${insights.model_auc.toFixed(2)} for predicting a later order.</p>`;
}
function renderTable(list) {
  const body = document.getElementById("rows");
  if (!body) return;
  const sorted = [...list].sort((a, b) => (a[state.sortKey] < b[state.sortKey] ? -1 : 1) * state.sortDir);
  const page = sorted.slice(0, 250);
  body.innerHTML = page.map((row) => `<tr><td>${row.InvoiceNo}</td><td>${row.invoice_date}</td><td>${row.country}</td><td>${row.known_customer}</td><td>${row.lines}</td><td>${row.units}</td><td>${money(row.revenue)}</td></tr>`).join("");
  const count = document.getElementById("count");
  if (count) count.textContent = `${list.length.toLocaleString()} invoices. Showing the first ${page.length}.`;
}
function exportCsv() {
  const list = filtered();
  const header = ["InvoiceNo", "invoice_date", "country", "known_customer", "lines", "units", "revenue"];
  const blob = new Blob([[header.join(",")].concat(list.map((row) => header.map((key) => row[key]).join(","))).join("\n")], { type: "text/csv" });
  const link = document.createElement("a");
  link.href = URL.createObjectURL(blob);
  link.download = "filtered-invoices.csv";
  link.click();
}
function render() {
  const list = filtered();
  const chip = document.getElementById("chip");
  if (chip) {
    if (state.cross) { chip.hidden = false; chip.textContent = `Filtered by ${state.cross.value}. Click it again to clear.`; chip.onclick = () => { state.cross = null; render(); }; }
    else chip.hidden = true;
  }
  renderKpis(list); renderCharts(list); renderInsights(); renderTable(list);
}
function bind() {
  ["month", "country"].forEach((id) => {
    const el = document.getElementById(id);
    if (el) el.addEventListener("change", () => { state[id] = el.value; render(); });
  });
  ["from", "to"].forEach((id) => {
    const el = document.getElementById(id);
    if (!el) return;
    el.value = state[id];
    el.addEventListener("change", () => { state[id] = el.value; render(); });
  });
  const search = document.getElementById("search");
  if (search) search.addEventListener("input", () => { state.search = search.value.trim().toLowerCase(); render(); });
  const exportButton = document.getElementById("export");
  if (exportButton) exportButton.addEventListener("click", exportCsv);
  document.querySelectorAll("th[data-key]").forEach((th) => th.addEventListener("click", () => {
    if (state.sortKey === th.dataset.key) state.sortDir *= -1; else { state.sortKey = th.dataset.key; state.sortDir = 1; }
    render();
  }));
  const themeButton = document.getElementById("theme");
  if (themeButton) themeButton.addEventListener("click", () => {
    localStorage.setItem("retail-theme", document.documentElement.getAttribute("data-theme") === "dark" ? "light" : "dark");
    theme(); render();
  });
}
async function boot() {
  theme();
  const payload = await (await fetch("data/invoices.json")).json();
  rows = payload.rows; insights = payload.insights;
  fillSelect("month", [...new Set(rows.map((row) => row.month))].sort());
  fillSelect("country", [...new Set(rows.map((row) => row.country))].sort());
  bind();
  document.getElementById("loading").hidden = true;
  document.getElementById("app").hidden = false;
  render();
}
boot();
