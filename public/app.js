const EXAMPLE =
  "Text Michaela that I'll be home in 20 minutes, schedule a meeting with Jared for 2pm and email him the marketing package in this folder.";

const $ = (id) => document.getElementById(id);
let plannedTasks = [];

async function loadStatus() {
  try {
    const res = await fetch("/api/status");
    const { integrations } = await res.json();
    renderStatus(integrations);
  } catch {
    /* status is best-effort */
  }
}

function renderStatus(i) {
  const chip = (label, on) =>
    `<span class="chip ${on ? "on" : "off"}">${label}: ${
      on ? "live" : "dry-run"
    }</span>`;
  $("status").innerHTML =
    chip("AI parser", i.parser) +
    chip("SMS", i.sms) +
    chip("Calendar/Email", i.google);
}

function fieldText(label, value, key) {
  return `<div class="field">
    <label>${label}</label>
    <input data-key="${key}" value="${escapeAttr(value ?? "")}" />
  </div>`;
}

function fieldArea(label, value, key) {
  return `<div class="field">
    <label>${label}</label>
    <textarea data-key="${key}" rows="2">${escapeHtml(value ?? "")}</textarea>
  </div>`;
}

function renderTask(task, idx) {
  let body = "";
  if (task.type === "sms") {
    body =
      fieldText("Recipient", task.recipient_name, "recipient_name") +
      fieldText("Phone (resolved)", task.to, "to") +
      fieldArea("Message", task.message, "message");
  } else if (task.type === "meeting") {
    body =
      fieldText("Attendee", task.attendee_name, "attendee_name") +
      fieldText("Title", task.title, "title") +
      fieldText("Start", task.start_iso, "start_iso") +
      fieldText("End", task.end_iso, "end_iso") +
      fieldText("Attendee email (resolved)", task.attendeeEmail, "attendeeEmail");
  } else if (task.type === "email") {
    const atts = (task.attachments || [])
      .map((a) => `<span class="attachment">📎 ${escapeHtml(a.name)}</span>`)
      .join("");
    body =
      fieldText("Recipient", task.email_recipient_name, "email_recipient_name") +
      fieldText("Email (resolved)", task.to, "to") +
      fieldText("Subject", task.subject, "subject") +
      fieldArea("Body", task.body, "body") +
      `<div class="field"><label>Attachments</label><div class="attachments">${
        atts || '<span class="attachment">none</span>'
      }</div></div>`;
  }

  const issues = (task.issues || []).length
    ? `<div class="issues">⚠ ${task.issues.map(escapeHtml).join(" ")}</div>`
    : "";

  return `<div class="task" data-idx="${idx}">
    <div class="task-head">
      <span class="task-type">${task.type}</span>
      <span class="task-summary">${escapeHtml(task.summary || "")}</span>
    </div>
    ${body}
    ${issues}
  </div>`;
}

function collectEdits() {
  document.querySelectorAll(".task").forEach((el) => {
    const idx = Number(el.dataset.idx);
    el.querySelectorAll("[data-key]").forEach((input) => {
      plannedTasks[idx][input.dataset.key] = input.value;
    });
  });
}

async function planTasks() {
  const prompt = $("prompt").value.trim();
  if (!prompt) return;
  setBusy($("parseBtn"), "Planning…");
  clearError();
  try {
    const res = await fetch("/api/parse", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ prompt }),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || "Failed to plan tasks.");
    plannedTasks = data.tasks;
    renderStatus(data.integrations);
    $("tasks").innerHTML = plannedTasks.map(renderTask).join("");
    $("planSection").classList.remove("hidden");
    $("resultsSection").classList.add("hidden");
    $("planNote").textContent = `${plannedTasks.length} task(s) planned. Edit anything, then run.`;
  } catch (err) {
    showError(err.message);
  } finally {
    resetBusy($("parseBtn"), "Plan tasks");
  }
}

async function runTasks() {
  collectEdits();
  setBusy($("runBtn"), "Running…");
  clearError();
  try {
    const res = await fetch("/api/execute", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ tasks: plannedTasks }),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || "Failed to run tasks.");
    renderResults(data.results);
  } catch (err) {
    showError(err.message);
  } finally {
    resetBusy($("runBtn"), "Run all tasks");
  }
}

function renderResults(results) {
  $("results").innerHTML = results
    .map((r) => {
      const cls = !r.ok ? "err" : r.dryRun ? "dry" : "ok";
      const badge = !r.ok ? "failed" : r.dryRun ? "dry run" : "done";
      return `<div class="result ${cls}">
        <div class="badge">${r.type} · ${badge}</div>
        <div>${escapeHtml(r.detail || "")}</div>
      </div>`;
    })
    .join("");
  $("resultsSection").classList.remove("hidden");
  $("resultsSection").scrollIntoView({ behavior: "smooth" });
}

// helpers
function setBusy(btn, label) {
  btn.dataset.label = btn.textContent;
  btn.textContent = label;
  btn.disabled = true;
}
function resetBusy(btn, label) {
  btn.textContent = label;
  btn.disabled = false;
}
function showError(msg) {
  clearError();
  const box = document.createElement("div");
  box.className = "error-box";
  box.id = "errorBox";
  box.textContent = msg;
  $("planSection").before(box);
}
function clearError() {
  document.getElementById("errorBox")?.remove();
}
function escapeHtml(s) {
  return String(s).replace(
    /[&<>"']/g,
    (c) =>
      ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c])
  );
}
function escapeAttr(s) {
  return escapeHtml(s).replace(/"/g, "&quot;");
}

$("parseBtn").addEventListener("click", planTasks);
$("runBtn").addEventListener("click", runTasks);
$("exampleBtn").addEventListener("click", () => ($("prompt").value = EXAMPLE));
loadStatus();
