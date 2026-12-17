// PaperPilot web interface (Part 2). Plain JavaScript, no build step.
// All text from the server is inserted with textContent, never innerHTML.

const $ = (id) => document.getElementById(id);
const STATUS_LABEL = { supported: "Supported", inferred: "Inferred", not_in_paper: "Not in paper" };

const state = { papers: [], paper: null, sessionId: null, busy: false, selectedMsg: null };

function el(tag, cls, text) {
  const node = document.createElement(tag);
  if (cls) node.className = cls;
  if (text !== undefined) node.textContent = text;
  return node;
}

class ApiError extends Error {
  constructor(code, message, retryable) { super(message); this.code = code; this.retryable = retryable; }
}

async function api(path, options = {}) {
  let res;
  try {
    res = await fetch(path, { headers: { "Content-Type": "application/json" }, ...options });
  } catch {
    throw new ApiError("network", "Cannot reach the PaperPilot server. Is it running?", true);
  }
  let body = null;
  try { body = await res.json(); } catch { /* non-JSON body */ }
  if (!res.ok) {
    const e = body && body.error;
    throw new ApiError(e ? e.code : "http_" + res.status, e ? e.message : "Unexpected server error.", e ? e.retryable : true);
  }
  return body;
}

// ---------- papers, sections, sessions ----------

async function init() {
  try {
    const health = await api("/api/health");
    $("backend-pill").textContent = "answers: " + health.backend;
    state.papers = await api("/api/papers");
  } catch (e) {
    showError(e, init);
    return;
  }
  const select = $("paper-select");
  select.replaceChildren(...state.papers.map((p) => {
    const o = el("option", null, p.title); o.value = p.doc_id; return o;
  }));
  select.onchange = () => selectPaper(select.value);
  if (state.papers.length) selectPaper(state.papers[0].doc_id);
}

async function selectPaper(docId) {
  try {
    state.paper = await api("/api/papers/" + encodeURIComponent(docId));
  } catch (e) { showError(e, () => selectPaper(docId)); return; }
  $("paper-abstract").textContent = state.paper.abstract;
  const nav = $("section-nav");
  const labels = sectionLabels(state.paper.sections);
  nav.replaceChildren(...state.paper.sections.map((s, i) => {
    const b = el("button", null, labels[i]);
    b.onclick = () => showSection(i);
    return b;
  }));
  await newSession();
}

async function newSession() {
  state.sessionId = null;
  $("messages").replaceChildren(el("div", "empty", "New session for “" + state.paper.title + "”. Ask a question."));
  clearEvidence();
  try {
    const s = await api("/api/sessions", { method: "POST", body: JSON.stringify({ doc_id: state.paper.doc_id }) });
    state.sessionId = s.session_id;
  } catch (e) { showError(e, newSession); }
}

// Sections are found by position, not by name: a paper can repeat a heading
// ("Introduction" twice) or have a section with no heading at all.
function sectionLabels(sections) {
  const seen = {};
  return sections.map((s, i) => {
    const name = s.name.trim() || `Untitled section ${i + 1}`;
    seen[name] = (seen[name] || 0) + 1;
    return seen[name] > 1 ? `${name} (${seen[name]})` : name;
  });
}

// Index of the section that holds a paragraph, or -1 if the paper does not have it.
function sectionOf(paragraphId) {
  return state.paper.sections.findIndex((s) => s.paragraphs.some((p) => p.paragraph_id === paragraphId));
}

function showSection(index, highlights = []) {
  const section = state.paper.sections[index];
  if (!section) return;
  [...$("section-nav").children].forEach((b, i) => b.classList.toggle("active", i === index));
  $("reader-title").textContent = "Section: " + sectionLabels(state.paper.sections)[index];
  const reader = $("reader");
  reader.replaceChildren();
  let first = null;
  for (const para of section.paragraphs) {
    const p = el("p");
    para.sentences.forEach((sentence, i) => {
      const hit = highlights.some((h) => h.paragraph_id === para.paragraph_id && h.sentence_ids.includes(i));
      const span = el(hit ? "mark" : "span", null, sentence + " ");
      if (hit && !first) first = span;
      p.appendChild(span);
    });
    reader.appendChild(p);
  }
  if (first) first.scrollIntoView({ block: "center", behavior: "smooth" });
}

// ---------- asking ----------

async function ask(question) {
  if (state.busy || !question.trim()) return;
  if (!state.sessionId) { await newSession(); if (!state.sessionId) return; }
  const messages = $("messages");
  messages.querySelector(".empty")?.remove();
  const userMsg = el("div", "msg user", question);
  messages.appendChild(userMsg);
  const pending = el("div", "msg pending", "Searching the paper…");
  messages.appendChild(pending);
  messages.scrollTop = messages.scrollHeight;
  setBusy(true);
  try {
    const record = await api(`/api/sessions/${state.sessionId}/questions`, {
      method: "POST", body: JSON.stringify({ question }),
    });
    pending.replaceWith(renderAnswer(record));
  } catch (e) {
    // A failed request never shows a partial answer: only the error and a retry.
    pending.remove();
    // Retry removes this question's own bubble (not whatever is last on screen) and asks again.
    // While another question is running, Retry does nothing and keeps the error visible.
    showError(e, () => {
      if (state.busy) return false;
      userMsg.remove();
      return ask(question);
    });
  } finally {
    setBusy(false);
    messages.scrollTop = messages.scrollHeight;
  }
}

function renderAnswer(record) {
  const box = el("div", "msg bot");
  box.appendChild(el("span", "badge " + record.status, STATUS_LABEL[record.status] || record.status));
  box.appendChild(el("div", null, record.answer));
  if (record.evidence.length) {
    box.appendChild(el("div", "muted", record.evidence.length + " cited passage(s), click to view"));
  }
  if (record.clarifications && record.clarifications.length) {
    const chips = el("div", "chips");
    for (const c of record.clarifications) {
      const chip = el("button", "chip", c);
      chip.onclick = (ev) => { ev.stopPropagation(); ask(c); };
      chips.appendChild(chip);
    }
    box.appendChild(chips);
  }
  box.onclick = () => selectAnswer(box, record);
  selectAnswer(box, record);
  return box;
}

function selectAnswer(box, record) {
  state.selectedMsg?.classList.remove("selected");
  box.classList.add("selected");
  state.selectedMsg = box;
  const ev = $("evidence");
  ev.replaceChildren();
  if (!record.evidence.length) {
    ev.appendChild(el("p", "muted", record.status === "not_in_paper"
      ? "No passage in the paper supports an answer to this question."
      : "No evidence returned."));
    return;
  }
  for (const item of record.evidence) {
    const q = el("div", "quote" + (record.status === "inferred" ? " inferred" : ""), "“" + item.quote + "”");
    // Same label as the section navigator, so "Introduction (2)" and "Untitled section N" match.
    const label = sectionLabels(state.paper.sections)[sectionOf(item.paragraph_id)] || item.section;
    q.appendChild(el("span", "where", `${label} · ${item.paragraph_id} · sentence ${item.sentence_ids.join(", ")}`));
    q.onclick = () => showEvidenceSection(record, item);
    ev.appendChild(q);
  }
  showEvidenceSection(record, record.evidence[0]);
}

// Opens the section that holds this evidence and highlights every cited sentence in it.
function showEvidenceSection(record, item) {
  const index = sectionOf(item.paragraph_id);
  showSection(index, record.evidence.filter((e) => sectionOf(e.paragraph_id) === index));
}

function clearEvidence() {
  $("evidence").replaceChildren(el("p", "muted", "Evidence for the selected answer appears here."));
  $("reader").replaceChildren(el("p", "muted", "Choose a section or an evidence quote."));
  $("reader-title").textContent = "Section text";
}

function showError(err, retry) {
  const box = el("div", "msg error", err.message);
  if (err.retryable && retry) {
    const b = el("button", "retry", "Retry");
    b.onclick = () => { if (retry() !== false) box.remove(); };
    box.appendChild(b);
  }
  $("messages").querySelector(".empty")?.remove();
  $("messages").appendChild(box);
}

function setBusy(busy) {
  state.busy = busy;
  $("ask-btn").disabled = busy;
  $("question").disabled = busy;
  if (!busy) $("question").focus();
}

$("ask-form").onsubmit = (e) => {
  e.preventDefault();
  const q = $("question").value;
  $("question").value = "";
  ask(q);
};
$("new-session").onclick = () => state.paper && newSession();

init();
