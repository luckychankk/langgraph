const appleForm = document.getElementById("apple-form");
const excelForm = document.getElementById("excel-form");
const uploadLog = document.getElementById("upload-log");
const computeForm = document.getElementById("compute-form");
const computeStatus = document.getElementById("compute-status");
const scoreCards = document.getElementById("score-cards");
const detailJson = document.getElementById("detail-json");
const downloadButtons = document.querySelectorAll(".download");

const formatJson = (value) => JSON.stringify(value, null, 2);

const handleUpload = async (event, url) => {
  event.preventDefault();
  const formData = new FormData(event.target);
  const res = await fetch(url, {
    method: "POST",
    body: formData,
  });
  const data = await res.json();
  uploadLog.textContent = formatJson(data);
};

if (appleForm) {
  appleForm.addEventListener("submit", (event) => handleUpload(event, "/upload/apple-health"));
}

if (excelForm) {
  excelForm.addEventListener("submit", (event) => handleUpload(event, "/upload/excel"));
}

if (computeForm) {
  computeForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    computeStatus.textContent = "Computing…";
    const windowWeeks = Number(document.getElementById("window-weeks").value);
    const payload = { user_id: "me", window_weeks: windowWeeks };
    const res = await fetch("/compute", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const data = await res.json();
    computeStatus.textContent = "Computation complete.";
    renderScores(data);
    detailJson.textContent = formatJson(data);
  });
}

const renderScores = (data) => {
  scoreCards.innerHTML = "";
  Object.entries(data).forEach(([metric, payload]) => {
    if (!payload || typeof payload !== "object" || !("score_0_100" in payload)) return;
    const card = document.createElement("div");
    card.className = "score-card";
    card.innerHTML = `
      <h3>${metric}</h3>
      <div class="score-value">${payload.score_0_100 ?? "–"}</div>
      <div class="score-badge">${formatReliability(payload.reliability)}</div>
    `;
    scoreCards.appendChild(card);
  });
};

const formatReliability = (reliability) => {
  if (!reliability) return "";
  return Object.entries(reliability)
    .map(([key, value]) => `${key}: ${value}`)
    .join(" • ");
};

downloadButtons.forEach((button) => {
  button.addEventListener("click", async () => {
    const name = button.dataset.name;
    const res = await fetch(`/download/${name}.csv`);
    if (!res.ok) {
      alert("CSV not available yet. Run computation first.");
      return;
    }
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${name}.csv`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
  });
});
