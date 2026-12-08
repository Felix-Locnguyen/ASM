/* Prediction page: enter an order -> POST /api/predict -> show result + history */
const API = "/api";

const fmtInt = (n) => Number(n).toLocaleString("en-US");
const fmtMoney = (n) => Number(n).toLocaleString("en-US", { maximumFractionDigits: 2 });
const fmtDate = (s) => new Date(s).toLocaleString("en-GB");

// Short meaning of each predicted class (shown under the result)
const NOTES = {
  High: "High priority: process this order immediately and contact the customer proactively.",
  Medium: "Medium priority: handle within the normal workflow.",
  Low: "Low priority: no special handling needed.",
};

// ===== Order lines =====
function addRow() {
  const row = document.createElement("div");
  row.className = "item-row";
  row.innerHTML = `
    <input type="text" class="item-desc" placeholder="Product description">
    <input type="number" class="item-qty" placeholder="Qty" min="1" value="1">
    <input type="number" class="item-price" placeholder="Unit price £" min="0.01" step="0.01" value="">
    <button class="btn-remove" title="Remove line">✕</button>`;
  row.querySelector(".btn-remove").addEventListener("click", () => row.remove());
  document.getElementById("items").appendChild(row);
}

document.getElementById("btn-add").addEventListener("click", addRow);
// Remove button of the first (already rendered) row
document.querySelector(".item-row .btn-remove").addEventListener("click", (e) => {
  const rows = document.querySelectorAll(".item-row");
  if (rows.length > 1) e.target.closest(".item-row").remove();
});

// ===== Read the form =====
function collectOrder() {
  const items = [];
  for (const row of document.querySelectorAll(".item-row")) {
    const desc = row.querySelector(".item-desc").value.trim();
    const qty = parseInt(row.querySelector(".item-qty").value, 10);
    const price = parseFloat(row.querySelector(".item-price").value);
    if (!desc) throw new Error("Product description cannot be empty.");
    if (!qty || qty < 1) throw new Error(`Invalid quantity in line "${desc}".`);
    if (!price || price <= 0) throw new Error(`Invalid unit price in line "${desc}".`);
    items.push({ description: desc, quantity: qty, unit_price: price });
  }
  return { country: document.getElementById("country").value, items };
}

// ===== Predict =====
async function doPredict() {
  const btn = document.getElementById("btn-predict");
  const errBox = document.getElementById("result-empty");

  let payload;
  try {
    payload = collectOrder();
  } catch (err) {
    errBox.textContent = err.message;
    return;
  }

  btn.disabled = true;
  btn.textContent = "Predicting...";
  try {
    const res = await fetch(`${API}/predict`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    showResult(await res.json());
    loadHistory();
  } catch (err) {
    errBox.textContent = `Prediction error: ${err.message}`;
  } finally {
    btn.disabled = false;
    btn.textContent = "🔮 Predict";
  }
}

function showResult(data) {
  document.getElementById("result-empty").hidden = true;
  document.getElementById("result-content").hidden = false;

  const badge = document.getElementById("result-badge");
  badge.textContent = data.priority;
  badge.className = `result-badge ${data.priority}`;

  document.getElementById("result-confidence").textContent =
    `Confidence: ${(data.confidence * 100).toFixed(1)}%`;

  // One probability bar per class
  document.getElementById("prob-list").innerHTML =
    ["High", "Medium", "Low"].map((cls) => {
      const p = (data.probabilities[cls] ?? 0) * 100;
      return `
        <div class="prob-row">
          <span>${cls}</span>
          <div class="prob-bar"><div class="prob-fill ${cls}" style="width:${p}%"></div></div>
          <span class="prob-value">${p.toFixed(1)}%</span>
        </div>`;
    }).join("");

  document.getElementById("result-total").textContent = "£" + fmtMoney(data.total_amount);
  document.getElementById("result-qty").textContent =
    `${data.n_items} lines / ${fmtInt(data.total_qty)} units`;
  document.getElementById("result-id").textContent = "#" + data.id;
  document.getElementById("result-note").textContent = NOTES[data.priority] || "";
}

// ===== Batch CSV prediction =====
let csvPredictionResults = [];

function setCsvStatus(message, kind = "") {
  const status = document.getElementById("csv-status");
  status.textContent = message;
  status.className = `csv-status ${kind}`.trim();
}

function renderCsvResults(data) {
  csvPredictionResults = data.results;
  const tbody = document.getElementById("csv-result-rows");
  tbody.replaceChildren();

  for (const result of data.results) {
    const row = document.createElement("tr");
    const values = [
      result.invoice_no,
      result.country,
      fmtInt(result.n_lines),
      fmtInt(result.total_qty),
      fmtMoney(result.total_amount),
      result.priority,
      `${(result.confidence * 100).toFixed(1)}%`,
    ];
    for (const value of values) {
      const cell = document.createElement("td");
      cell.textContent = value;
      if (value === result.priority) cell.className = "csv-priority";
      row.appendChild(cell);
    }
    tbody.appendChild(row);
  }

  document.getElementById("csv-summary").textContent =
    `${data.invoice_count} invoices predicted from ${fmtInt(data.rows_used)} valid rows; ` +
    `${fmtInt(data.rows_ignored)} invalid or cancelled rows skipped.`;
  document.getElementById("csv-results-wrap").hidden = false;
  document.getElementById("btn-download-csv").hidden = data.results.length === 0;
}

async function predictCsv() {
  const input = document.getElementById("csv-file");
  const file = input.files[0];
  if (!file) {
    setCsvStatus("Select a CSV file first.", "error");
    return;
  }
  if (!file.name.toLowerCase().endsWith(".csv")) {
    setCsvStatus("Please select a .csv file.", "error");
    return;
  }
  if (file.size > 3 * 1024 * 1024) {
    setCsvStatus("File is too large. Maximum upload size is 3 MiB.", "error");
    return;
  }

  const button = document.getElementById("btn-upload-predict");
  button.disabled = true;
  button.textContent = "Uploading and predicting...";
  setCsvStatus("");
  try {
    const form = new FormData();
    form.append("file", file);
    const response = await fetch(`${API}/predict/upload`, {
      method: "POST",
      body: form,
    });
    const data = await response.json().catch(() => ({}));
    if (!response.ok) {
      throw new Error(data.detail || `HTTP ${response.status}`);
    }
    renderCsvResults(data);
    setCsvStatus("CSV prediction completed.", "success");
  } catch (error) {
    setCsvStatus(`CSV prediction failed: ${error.message}`, "error");
  } finally {
    button.disabled = false;
    button.textContent = "Upload and predict";
  }
}

function downloadCsvResults() {
  if (!csvPredictionResults.length) return;
  const columns = [
    "invoice_no", "country", "invoice_date", "n_lines", "total_qty",
    "total_amount", "priority", "confidence",
  ];
  const escapeCsv = (value) => `"${String(value ?? "").replaceAll('"', '""')}"`;
  const content = [
    columns.join(","),
    ...csvPredictionResults.map((row) => columns.map((column) => escapeCsv(row[column])).join(",")),
  ].join("\r\n");
  const url = URL.createObjectURL(new Blob([content], { type: "text/csv;charset=utf-8" }));
  const link = document.createElement("a");
  link.href = url;
  link.download = "invoice-predictions.csv";
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

// ===== History =====
async function loadHistory() {
  const tbody = document.getElementById("history-rows");
  try {
    const rows = await (await fetch(`${API}/predictions?limit=15`)).json();
    tbody.innerHTML = rows.length
      ? rows.map((p) => `
          <tr>
            <td>${p.id}</td>
            <td>${fmtDate(p.created_at)}</td>
            <td>${p.country}</td>
            <td>${p.n_items}</td>
            <td>${fmtMoney(p.total_amount)}</td>
            <td><span class="badge badge-${p.priority}">${p.priority}</span></td>
            <td>${(p.confidence * 100).toFixed(1)}%</td>
          </tr>`).join("")
      : `<tr><td colspan="7" class="loading">No predictions yet.</td></tr>`;
  } catch (err) {
    tbody.innerHTML = `<tr><td colspan="7" class="loading">Failed to load history.</td></tr>`;
  }
}

// ===== Target note: fill the thresholds from the API =====
async function loadTargetNote() {
  try {
    const t = (await (await fetch(`${API}/stats`)).json()).label_thresholds;
    document.getElementById("target-note-body").textContent =
      `Low ≤ ${fmtMoney(t.low_max)} < Medium ≤ ${fmtMoney(t.medium_max)} < High`;
  } catch (err) {
    // API unreachable -> keep the placeholder text
  }
}

document.getElementById("btn-predict").addEventListener("click", doPredict);
document.getElementById("btn-upload-predict").addEventListener("click", predictCsv);
document.getElementById("btn-download-csv").addEventListener("click", downloadCsvResults);
loadHistory();
loadTargetNote();
