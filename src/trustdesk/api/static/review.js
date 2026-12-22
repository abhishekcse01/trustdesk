// TrustDesk review page (roadmap task 4E). Plain JavaScript, no libraries.
//
// Safety rule for this file: every piece of text that comes from the model, the retrieved
// policies or the uploaded spreadsheet is UNTRUSTED. It is only ever put on the page with
// `textContent` (shown as plain text, never parsed as HTML), and only http(s) URLs become links.
"use strict";

const $ = (id) => document.getElementById(id);
let questionnaireId = null; // the uploaded sheet we are working on
let currentThread = null; // the question shown in the review panel

// ---- small helpers -------------------------------------------------------------------------

function showMessage(text, isError = false) {
  const m = $("message");
  m.textContent = text;
  m.className = isError ? "error" : "";
}

// Create an element and set its text safely (textContent never runs HTML).
function el(tag, text, className) {
  const node = document.createElement(tag);
  if (text !== undefined && text !== null) node.textContent = String(text);
  if (className) node.className = className;
  return node;
}

// Return a link only for http: and https: URLs; anything else (javascript:, data:, ...) is
// shown as plain text so it can never run.
function safeLink(url, label) {
  let parsed;
  try {
    parsed = new URL(String(url));
  } catch {
    return el("span", label || url);
  }
  if (parsed.protocol !== "http:" && parsed.protocol !== "https:") {
    return el("span", label || url);
  }
  const a = el("a", label || parsed.href);
  a.href = parsed.href;
  a.target = "_blank";
  a.rel = "noopener noreferrer";
  return a;
}

// Call the API and return parsed JSON, or throw an Error with the server's message.
async function api(method, path, body) {
  const options = { method, headers: {} };
  const key = $("api-key").value.trim();
  if (key) options.headers["X-API-Key"] = key;
  if (body instanceof FormData) {
    options.body = body;
  } else if (body !== undefined) {
    options.headers["Content-Type"] = "application/json";
    options.body = JSON.stringify(body);
  }
  const response = await fetch(path, options);
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    const detail = typeof data.detail === "string" ? data.detail : JSON.stringify(data.detail);
    throw new Error(`${response.status}: ${detail || response.statusText}`);
  }
  return data;
}

// ---- 1. upload and run ---------------------------------------------------------------------

async function upload(event) {
  event.preventDefault();
  const file = $("file").files[0];
  if (!file) return;
  const form = new FormData();
  form.append("file", file);
  showMessage("Uploading...");
  try {
    const data = await api("POST", "/questionnaires", form);
    setQuestionnaire(data.id);
    const m = data.mapping;
    $("upload-info").textContent =
      `Questionnaire ${data.id}: ${data.questions} questions found on sheet "${m.sheet}" ` +
      `(questions in column ${m.question_col}, answers go to column ${m.answer_col}).`;
    $("run-button").hidden = false;
    showMessage("Uploaded. Press Run when ready.");
    await loadProgress();
  } catch (e) {
    showMessage(`Upload failed: ${e.message}`, true);
  }
}

async function runAll() {
  $("run-button").disabled = true;
  showMessage("Running... with the local model this takes about 25 s per question.");
  try {
    const data = await api("POST", `/questionnaires/${encodeURIComponent(questionnaireId)}/run`);
    showMessage(`Done: ${data.pending} waiting for review, ${data.finished} finished.`);
    $("run-button").hidden = true;
    await loadProgress();
  } catch (e) {
    showMessage(`Run failed: ${e.message}`, true);
    $("run-button").disabled = false;
  }
}

function setQuestionnaire(id) {
  questionnaireId = id;
  history.replaceState(null, "", `#q=${encodeURIComponent(id)}`); // survives a page refresh
  $("export-link").href = "#"; // the click handler downloads it with the API key header
}

// A plain link cannot send the X-API-Key header, so fetch the file and save it from memory.
async function downloadExport(event) {
  event.preventDefault();
  const headers = {};
  const key = $("api-key").value.trim();
  if (key) headers["X-API-Key"] = key;
  const response = await fetch(`/questionnaires/${encodeURIComponent(questionnaireId)}/export`, {
    headers,
  });
  if (!response.ok) {
    const data = await response.json().catch(() => ({}));
    showMessage(`Export failed: ${response.status}: ${data.detail || response.statusText}`, true);
    return;
  }
  const url = URL.createObjectURL(await response.blob());
  const link = document.createElement("a");
  link.href = url;
  link.download = `answers-${questionnaireId}.xlsx`;
  link.click();
  URL.revokeObjectURL(url);
}

// ---- 2. progress table ---------------------------------------------------------------------

async function loadProgress() {
  const data = await api("GET", `/questionnaires/${encodeURIComponent(questionnaireId)}`);
  $("progress-section").hidden = false;
  $("counts").textContent = Object.entries(data.counts)
    .map(([status, n]) => `${n} ${status}`)
    .join(" · ");
  $("run-button").hidden = !("not_run" in data.counts);
  const body = $("question-rows");
  body.replaceChildren();
  for (const item of data.items) {
    const tr = document.createElement("tr");
    tr.dataset.thread = item.thread_id;
    if (item.thread_id === currentThread) tr.classList.add("selected");
    tr.append(el("td", item.row), el("td", item.question));
    tr.append(el("td", item.status, `status-${item.status}`));
    if (item.status !== "not_run") tr.addEventListener("click", () => loadQuestion(item.thread_id));
    body.append(tr);
  }
}

// ---- 3. review panel -----------------------------------------------------------------------

async function loadQuestion(threadId) {
  try {
    const q = await api("GET", `/questions/${encodeURIComponent(threadId)}`);
    currentThread = threadId;
    for (const tr of $("question-rows").children) {
      tr.classList.toggle("selected", tr.dataset.thread === threadId);
    }
    renderQuestion(q);
  } catch (e) {
    showMessage(`Could not load the question: ${e.message}`, true);
  }
}

function renderQuestion(q) {
  $("detail-section").hidden = false;
  $("d-row").textContent = threadIdRow(q.thread_id);
  $("d-status").textContent = q.status;
  $("d-question").textContent = q.question;

  const flags = q.guard_flags || [];
  $("d-guard").hidden = flags.length === 0;
  $("d-guard").textContent = `Guard flags: ${flags.join(", ")}`;

  const d = q.draft || {};
  $("d-choice").textContent = d.abstain ? "abstained" : d.answer_choice || "no choice";
  $("d-answer").textContent = d.abstain ? d.abstain_reason : d.answer_text;
  $("d-final-wrap").hidden = q.final_answer === undefined;
  $("d-final").textContent = q.final_answer === "" ? "(rejected, left empty)" : q.final_answer;

  // chunk_id -> source, so every citation can link to the page it came from
  const sources = new Map((q.sources || []).map((s) => [s.chunk_id, s]));
  const checks = new Map((q.checks || []).map((c) => [c.chunk_id, c]));

  const citations = $("d-citations");
  citations.replaceChildren();
  for (const c of d.citations || []) {
    const li = el("li");
    li.append(el("blockquote", c.quote));
    const check = checks.get(c.chunk_id);
    if (check) {
      const ok = check.in_context && check.quote_found;
      li.append(el("span", ok ? "quote verified " : "quote NOT verified ", ok ? "ok" : "bad"));
    }
    const src = sources.get(c.chunk_id);
    li.append(src ? safeLink(src.url, src.section || src.url) : el("span", c.chunk_id, "muted"));
    citations.append(li);
  }
  if (!citations.children.length) citations.append(el("li", "No citations", "muted"));

  const scores = $("d-scores");
  scores.replaceChildren();
  const v = q.verification || {};
  for (const key of ["route", "confidence", "evidence", "citation_ratio", "support", "reason"]) {
    if (v[key] === undefined) continue;
    const tr = document.createElement("tr");
    tr.append(el("td", key), el("td", v[key]));
    scores.append(tr);
  }

  const list = $("d-sources");
  list.replaceChildren();
  for (const s of q.sources || []) {
    const li = el("li");
    li.append(safeLink(s.url, s.section || s.url), el("span", ` (${s.chunk_id})`, "muted"));
    list.append(li);
  }

  const pending = q.status === "pending";
  $("review-controls").hidden = !pending;
  if (pending) $("edit-text").value = d.abstain ? "" : d.answer_text || "";
}

function threadIdRow(threadId) {
  return String(threadId).split("-").pop();
}

async function review(decision) {
  const reviewer = $("reviewer").value.trim();
  if (!reviewer) {
    showMessage("Type your name in the Reviewer box first (it goes into the audit log).", true);
    $("reviewer").focus();
    return;
  }
  const text = $("edit-text").value;
  if (decision === "edit" && !text.trim()) {
    showMessage("Write your answer in the box before saving an edit.", true);
    return;
  }
  try {
    const q = await api("POST", `/questions/${encodeURIComponent(currentThread)}/review`, {
      decision,
      reviewer,
      text: decision === "edit" ? text : "",
    });
    showMessage(`Row ${threadIdRow(currentThread)}: ${q.status}.`);
    renderQuestion(q);
    await loadProgress();
  } catch (e) {
    showMessage(`Review failed: ${e.message}`, true);
  }
}

// ---- start-up ------------------------------------------------------------------------------

document.addEventListener("DOMContentLoaded", () => {
  $("reviewer").value = localStorage.getItem("trustdesk-reviewer") || "";
  $("reviewer").addEventListener("change", () =>
    localStorage.setItem("trustdesk-reviewer", $("reviewer").value.trim()),
  );
  $("api-key").value = sessionStorage.getItem("trustdesk-key") || "";
  $("api-key").addEventListener("change", () =>
    sessionStorage.setItem("trustdesk-key", $("api-key").value.trim()),
  );
  $("export-link").addEventListener("click", downloadExport);
  $("upload-form").addEventListener("submit", upload);
  $("run-button").addEventListener("click", runAll);
  for (const button of document.querySelectorAll("[data-decision]")) {
    button.addEventListener("click", () => review(button.dataset.decision));
  }
  // After a refresh, reopen the questionnaire named in the address (#q=<id>).
  const match = location.hash.match(/^#q=([0-9a-f]+)$/);
  if (match) {
    setQuestionnaire(match[1]);
    loadProgress().catch(() => showMessage("That questionnaire is gone (the server restarted)."));
  }
});
