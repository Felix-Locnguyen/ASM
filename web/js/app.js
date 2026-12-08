/* Dashboard: load /api/stats + /api/invoices, draw charts and table */
const API = "http://127.0.0.1:8000/api";

const state = { page: 1, limit: 20, priority: "", country: "" };

const fmtInt = (n) => Number(n).toLocaleString("en-US");
const fmtMoney = (n) => Number(n).toLocaleString("en-US", { maximumFractionDigits: 0 });
const fmtDate = (s) => new Date(s).toLocaleString("en-GB");

const COLORS = { High: "#dc2626", Medium: "#f59e0b", Low: "#16a34a" };

// ===== Stat cards + charts =====
async function loadStats() {
  try {
    const res = await fetch(`${API}/stats`);
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const s = await res.json();

  document.getElementById("card-total").textContent = fmtInt(s.total_invoices);
  document.getElementById("card-revenue").textContent = "£" + fmtMoney(s.total_revenue);
  document.getElementById("card-avg").textContent = "£" + fmtMoney(s.avg_invoice);
  const high = s.priority_distribution.find((p) => p.priority === "High");
  document.getElementById("card-high").textContent = high ? high.percentage + "%" : "—";

  // Fill the target note: what "priority" means (thresholds from the API)
  const t = s.label_thresholds;
  document.getElementById("target-note-body").textContent =
    `Low ≤ ${fmtMoney(t.low_max)} < Medium ≤ ${fmtMoney(t.medium_max)} < High`;

  // Chart 1: doughnut - target label distribution
  new Chart(document.getElementById("chart-priority"), {
    type: "doughnut",
    data: {
      labels: s.priority_distribution.map((p) => p.priority),
      datasets: [{
        data: s.priority_distribution.map((p) => p.count),
        backgroundColor: s.priority_distribution.map((p) => COLORS[p.priority]),
        borderWidth: 2,
      }],
    },
    options: { plugins: { legend: { position: "bottom" } } },
  });

  // Chart 2: horizontal bar - top countries by revenue
  new Chart(document.getElementById("chart-countries"), {
    type: "bar",
    data: {
      labels: s.top_countries.map((c) => c.country),
      datasets: [{
        label: "Revenue (£)",
        data: s.top_countries.map((c) => c.revenue),
        backgroundColor: "#2563eb",
        borderRadius: 6,
      }],
    },
    options: {
      indexAxis: "y",
      plugins: { legend: { display: false } },
      scales: { x: { ticks: { callback: (v) => fmtMoney(v) } } },
    },
  });

  // Chart 3: line - monthly revenue
  new Chart(document.getElementById("chart-monthly"), {
    type: "line",
    data: {
      labels: s.monthly_revenue.map((m) => m.month),
      datasets: [{
        label: "Revenue (£)",
        data: s.monthly_revenue.map((m) => m.revenue),
        borderColor: "#2563eb",
        backgroundColor: "rgba(37,99,235,.12)",
        fill: true,
        tension: 0.3,
      }],
    },
    options: {
      plugins: { legend: { display: false } },
      scales: { y: { ticks: { callback: (v) => fmtMoney(v) } } },
    },
  });
  } catch (err) {
    ["card-total", "card-revenue", "card-avg", "card-high"].forEach((id) => {
      document.getElementById(id).textContent = "—";
    });
    console.error("Failed to load dashboard stats:", err);
  }
}

// ===== Invoice table =====
async function loadInvoices() {
  const tbody = document.getElementById("invoice-rows");
  const params = new URLSearchParams({ page: state.page, limit: state.limit });
  if (state.priority) params.set("priority", state.priority);
  if (state.country) params.set("country", state.country);

  try {
    const res = await fetch(`${API}/invoices?${params}`);
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const data = await res.json();

    tbody.innerHTML = data.items.length
      ? data.items.map((inv) => `
          <tr>
            <td><strong>${inv.invoice_no}</strong></td>
            <td>${inv.customer_id}</td>
            <td>${inv.country}</td>
            <td>${fmtDate(inv.invoice_date)}</td>
            <td>${inv.n_lines}</td>
            <td>${fmtInt(inv.total_qty)}</td>
            <td><strong>${fmtMoney(inv.total_amount)}</strong></td>
            <td><span class="badge badge-${inv.priority}">${inv.priority}</span></td>
          </tr>`).join("")
      : `<tr><td colspan="8" class="loading">No invoices found.</td></tr>`;

    const totalPages = Math.max(1, Math.ceil(data.total / state.limit));
    document.getElementById("page-info").textContent =
      `Page ${state.page}/${totalPages} · ${fmtInt(data.total)} invoices`;
    document.getElementById("page-prev").disabled = state.page <= 1;
    document.getElementById("page-next").disabled = state.page >= totalPages;
  } catch (err) {
    tbody.innerHTML = `<tr><td colspan="8" class="loading">Failed to load: ${err.message}</td></tr>`;
  }
}

// ===== Events =====
document.getElementById("page-prev").addEventListener("click", () => {
  if (state.page > 1) { state.page--; loadInvoices(); }
});
document.getElementById("page-next").addEventListener("click", () => {
  state.page++; loadInvoices();
});
document.getElementById("filter-priority").addEventListener("change", (e) => {
  state.priority = e.target.value; state.page = 1; loadInvoices();
});
// Use "change" (fires on Enter/blur) instead of "input" - no debounce needed
document.getElementById("filter-country").addEventListener("change", (e) => {
  state.country = e.target.value.trim(); state.page = 1; loadInvoices();
});

loadStats();
loadInvoices();
