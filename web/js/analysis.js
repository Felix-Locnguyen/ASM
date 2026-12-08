/* Analysis page: dataset EDA + model evaluation charts (GET /api/evaluation) */
const API = "http://127.0.0.1:8000/api";
const COLORS = { High: "#dc2626", Medium: "#f59e0b", Low: "#16a34a" };

const fmtInt = (n) => Number(n).toLocaleString("en-US");
const fmtPct = (n) => (n * 100).toFixed(1) + "%";
// 6 significant digits keeps tiny prices (0.0001) readable alongside big totals
const fmtNum = (n) => Number(n).toLocaleString("en-US", { maximumSignificantDigits: 6 });

async function loadAnalysis() {
  const errBox = document.getElementById("analysis-error");
  try {
    const res = await fetch(`${API}/evaluation`);
    if (!res.ok) {
      const body = await res.json().catch(() => ({}));
      throw new Error(body.detail || `HTTP ${res.status}`);
    }
    const data = await res.json();
    renderDataset(data);
    renderMetricCards(data);
    renderMatrix(data.confusion_matrix);
    renderMetricsTable(data);
    renderROC(data.roc);
    renderPR(data.pr);
    document.getElementById("gen-note").textContent =
      `Generated ${data.generated_at} (UTC) · refresh with: python ml/evaluate.py`;
  } catch (err) {
    errBox.hidden = false;
    errBox.textContent = `Failed to load evaluation data: ${err.message}`;
  }
}

// ---------- Dataset ----------
function renderDataset(d) {
  const dist = d.class_distribution;
  const imb = d.imbalance;
  document.getElementById("ds-total").textContent = fmtInt(d.n_invoices);
  document.getElementById("ds-ratio").textContent = `${imb.ratio} : 1`;
  document.getElementById("ds-imb-note").textContent = `${imb.majority} vs ${imb.minority}`;
  document.getElementById("ds-imbalanced").textContent = imb.is_imbalanced ? "Yes" : "No";
  document.getElementById("ds-imbalanced-note").textContent =
    imb.is_imbalanced ? "rule of thumb: ratio ≥ 2 : 1" : "classes roughly balanced";

  const withMissing = d.missing_values.filter((m) => m.missing > 0);
  document.getElementById("ds-missing").textContent =
    `${withMissing.length} / ${d.missing_values.length || 0}`;
  document.getElementById("ds-missing-note").textContent =
    d.missing_values.length ? "columns in raw_orders" : "raw_orders not found";

  // Bar chart: invoices per class (colored like the dashboard)
  new Chart(document.getElementById("chart-class"), {
    type: "bar",
    data: {
      labels: dist.map((r) => r.priority),
      datasets: [{
        data: dist.map((r) => r.count),
        backgroundColor: dist.map((r) => COLORS[r.priority]),
        borderRadius: 6,
      }],
    },
    options: {
      plugins: {
        legend: { display: false },
        tooltip: { callbacks: {
          label: (c) => `${fmtInt(c.parsed.y)} invoices (${dist[c.dataIndex].percentage}%)`,
        } },
      },
      scales: { y: { ticks: { callback: (v) => fmtInt(v) } } },
    },
  });

  // Horizontal bar: % missing per column (only columns that have any)
  if (!withMissing.length) {
    document.getElementById("chart-missing").hidden = true;
    document.getElementById("missing-none").hidden = false;
  } else {
    new Chart(document.getElementById("chart-missing"), {
      type: "bar",
      data: {
        labels: withMissing.map((m) => m.column),
        datasets: [{
          data: withMissing.map((m) => m.percent),
          backgroundColor: "#2563eb",
          borderRadius: 6,
        }],
      },
      options: {
        indexAxis: "y",
        plugins: {
          legend: { display: false },
          tooltip: { callbacks: {
            label: (c) => `${c.parsed.x}% missing (${fmtInt(withMissing[c.dataIndex].missing)} rows)`,
          } },
        },
        scales: { x: { ticks: { callback: (v) => v + "%" } } },
      },
    });
  }

  document.getElementById("feature-rows").innerHTML = d.feature_summary.map((f) => `
    <tr>
      <td><strong>${f.feature}</strong></td>
      <td>${fmtNum(f.min)}</td><td>${fmtNum(f.q25)}</td><td>${fmtNum(f.median)}</td>
      <td>${fmtNum(f.mean)}</td><td>${fmtNum(f.q75)}</td><td>${fmtNum(f.max)}</td>
    </tr>`).join("");
}

// ---------- Evaluation ----------
function renderMetricCards(d) {
  const macroF1 = d.metrics.find((m) => m.class === "macro avg");
  document.getElementById("ev-accuracy").textContent = fmtPct(d.accuracy);
  document.getElementById("ev-auc").textContent = fmtPct(d.roc_auc.macro);
  document.getElementById("ev-f1").textContent = macroF1 ? fmtPct(macroF1.f1) : "—";
  document.getElementById("ev-n").textContent = fmtInt(d.n_test);
}

// Confusion matrix as a shaded heat table (darker = more samples)
function renderMatrix(cm) {
  const { labels, matrix } = cm;
  const max = Math.max(...matrix.flat(), 1);
  let html = `<tr><th>true \ pred</th>${labels.map((l) => `<th>${l}</th>`).join("")}</tr>`;
  matrix.forEach((row, i) => {
    html += `<tr><th>${labels[i]}</th>` + row.map((v) => {
      const a = v / max;
      return `<td class="matrix-cell"
        style="background:rgba(17,17,17,${(0.06 + 0.9 * a).toFixed(3)});color:${a > 0.45 ? "#fff" : "#111"}">${v}</td>`;
    }).join("") + "</tr>";
  });
  document.getElementById("matrix-table").innerHTML = html;
}

function renderMetricsTable(d) {
  const auc = d.roc_auc;
  const aucOf = (name) => {
    if (name in auc) return fmtPct(auc[name]);
    if (name === "weighted avg") return "—";   // one-vs-rest AUC not averaged by support
    return "—";
  };
  document.getElementById("metrics-table").innerHTML = `
    <thead><tr><th>Class</th><th>Precision</th><th>Recall</th><th>F1</th><th>ROC-AUC</th><th>Support</th></tr></thead>
    <tbody>${d.metrics.map((m) => `
      <tr>
        <td><strong>${m.class}</strong></td>
        <td>${fmtPct(m.precision)}</td>
        <td>${fmtPct(m.recall)}</td>
        <td>${fmtPct(m.f1)}</td>
        <td>${aucOf(m.class)}</td>
        <td>${fmtInt(m.support)}</td>
      </tr>`).join("")}</tbody>`;
}

// ROC: one curve per class + a ★ at the optimal threshold + random-guess diagonal
function renderROC(curves) {
  const datasets = curves.map((c) => {
    const optIdx = c.points.findIndex(
      (p) => p[0] === c.optimal.fpr && p[1] === c.optimal.tpr);
    return {
      label: c.class,
      data: c.points.map(([x, y]) => ({ x, y })),
      borderColor: COLORS[c.class],
      backgroundColor: COLORS[c.class],
      showLine: true,
      pointRadius: c.points.map((_, i) => (i === optIdx ? 9 : 0)),
      pointStyle: c.points.map((_, i) => (i === optIdx ? "star" : "rect")),
      borderWidth: 2,
    };
  });

  datasets.push({
    label: "Random guess",
    data: [{ x: 0, y: 0 }, { x: 1, y: 1 }],
    borderColor: "#bbbbbb",
    borderDash: [6, 6],
    pointRadius: 0,
    showLine: true,
  });

  new Chart(document.getElementById("chart-roc"), {
    type: "scatter",
    data: { datasets },
    options: {
      plugins: {
        legend: { labels: { filter: (item) => !item.text.includes("★") } },
        tooltip: { callbacks: {
          label: (c) => {
            const ds = c.dataset;
            const starIdx = ds.pointRadius ? ds.pointRadius.findIndex((r) => r > 0) : -1;
            if (starIdx === c.dataIndex && ds.label !== "Random guess") {
              const curve = curves.find((k) => k.class === ds.label);
              return `${ds.label} ★ optimal threshold ${curve.optimal.threshold} (tpr ${curve.optimal.tpr}, fpr ${curve.optimal.fpr})`;
            }
            return `${ds.label}: fpr ${c.parsed.x.toFixed(3)}, tpr ${c.parsed.y.toFixed(3)}`;
          },
        } },
      },
      scales: {
        x: { type: "linear", min: 0, max: 1, title: { display: true, text: "False Positive Rate" } },
        y: { min: 0, max: 1, title: { display: true, text: "True Positive Rate" } },
      },
    },
  });
}

// Precision-Recall: one curve per class, AP shown in the legend
function renderPR(curves) {
  new Chart(document.getElementById("chart-pr"), {
    type: "scatter",
    data: {
      datasets: curves.map((c) => ({
        label: `${c.class} (AP ${c.average_precision.toFixed(2)})`,
        data: c.points.map(([x, y]) => ({ x, y })),   // x = recall, y = precision
        borderColor: COLORS[c.class],
        backgroundColor: COLORS[c.class],
        showLine: true,
        pointRadius: 0,
        borderWidth: 2,
      })),
    },
    options: {
      plugins: { legend: { position: "bottom" } },
      scales: {
        x: { type: "linear", min: 0, max: 1, title: { display: true, text: "Recall" } },
        y: { min: 0, max: 1, title: { display: true, text: "Precision" } },
      },
    },
  });
}

loadAnalysis();
