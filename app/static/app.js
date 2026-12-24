// BillBharosa pages. Plain JavaScript, no build step (BRD 5).
// Text from a bill is only ever put on the page with textContent, never as HTML.
"use strict";

const $ = (sel, root = document) => root.querySelector(sel);
const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));

// ------------------------------------------------------------ person (no login)

function who() {
  return { name: localStorage.getItem("bb_person"), role: localStorage.getItem("bb_role") };
}

function showPerson() {
  const p = who();
  const button = $("#person-button");
  button.textContent = p.name ? `${p.name} (${p.role})` : "Choose your name";
  $$(".manager-only").forEach((el) => { el.hidden = p.role !== "manager"; });
}

function askPerson() {
  const dialog = $("#person-dialog");
  const form = $("#person-form");
  const p = who();
  form.name.value = p.name || "";
  form.role.value = p.role || "executive";
  dialog.showModal();
}

$("#person-form").addEventListener("submit", (event) => {
  const form = event.target;
  const name = form.name.value.trim();
  if (!name) { event.preventDefault(); return; }
  localStorage.setItem("bb_person", name);
  localStorage.setItem("bb_role", form.role.value);
  showPerson();
});
$("#person-button").addEventListener("click", askPerson);

// ------------------------------------------------------------ talking to the API

function toast(text, bad = false) {
  const el = $("#toast");
  el.textContent = text;
  el.className = bad ? "toast bad" : "toast";
  el.hidden = false;
  clearTimeout(toast.timer);
  toast.timer = setTimeout(() => { el.hidden = true; }, 6000);
}

async function api(method, path, body) {
  const p = who();
  if (method !== "GET" && !p.name) {
    askPerson();
    throw new Error("Choose your name first");
  }
  // Percent-encoded, so a name in any script fits in a header (the server decodes it).
  const headers = { "X-Person": encodeURIComponent(p.name || ""), "X-Role": p.role || "" };
  const options = { method, headers };
  if (body instanceof FormData) {
    options.body = body;
  } else if (body !== undefined) {
    headers["Content-Type"] = "application/json";
    options.body = JSON.stringify(body);
  }
  let response;
  try {
    response = await fetch(path, options);
  } catch (error) {
    toast("The app cannot be reached. Is it still running?", true);
    throw error;
  }
  const type = response.headers.get("content-type") || "";
  const data = type.includes("json") ? await response.json() : await response.blob();
  if (!response.ok) {
    const message = data && data.error ? data.error.message : `Error ${response.status}`;
    toast(message, true);
    throw new Error(message);
  }
  return data;
}

function quiet(promise) { return promise.catch(() => undefined); }

async function checkHealth() {
  try {
    const health = await (await fetch("/api/health")).json();
    const banner = $("#patram-banner");
    banner.hidden = health.patram_reachable;
    banner.textContent = health.message || "";
  } catch (_) { /* the page still works */ }
}

function formData(form) {
  const out = {};
  new FormData(form).forEach((value, key) => { out[key] = String(value).trim(); });
  return out;
}

function indianMoney(amount) {
  const [whole, paise] = amount.toFixed(2).split(".");
  const last3 = whole.slice(-3);
  const rest = whole.slice(0, -3).replace(/\B(?=(\d{2})+(?!\d))/g, ",");
  return `₹${rest ? rest + "," : ""}${last3}.${paise}`;
}

// ------------------------------------------------------------ My bills

function setUpBills() {
  const input = $("#upload-input");
  const box = $("#upload-box");
  if (!input) return;
  const send = async (files) => {
    if (!files.length) return;
    const chosen = Array.from(files);
    if (chosen.length > 20) {
      toast(`Choose at most 20 files at once; you chose ${chosen.length}. Nothing was uploaded.`, true);
      return;
    }
    const form = new FormData();
    chosen.forEach((f) => form.append("files", f, f.name));
    try {
      const out = await api("POST", "/api/bills", form);
      const list = $("#upload-refused");
      list.replaceChildren(...out.refused.map((r) => {
        const li = document.createElement("li");
        li.textContent = `${r.file_name}: ${r.error.message}`;
        return li;
      }));
      toast(`${out.bills.length} bill(s) uploaded`);
      setTimeout(() => location.reload(), out.refused.length ? 2500 : 500);
    } catch (_) { /* toast shown */ }
  };
  input.addEventListener("change", () => send(input.files));
  box.addEventListener("dragover", (e) => { e.preventDefault(); box.classList.add("over"); });
  box.addEventListener("dragleave", () => box.classList.remove("over"));
  box.addEventListener("drop", (e) => {
    e.preventDefault();
    box.classList.remove("over");
    send(e.dataTransfer.files);
  });

  const all = $("#approve-ready");
  all.addEventListener("click", async () => {
    const ids = all.dataset.ids.split(",").filter(Boolean);
    const total = all.dataset.total.split(",").filter(Boolean)
      .reduce((sum, t) => sum + Number(t), 0);
    if (!ids.length) return;
    if (!confirm(`Approve ${ids.length} ready bill(s) with a total of ${indianMoney(total)}?`)) return;
    try {
      const out = await api("POST", "/api/bills/approve-ready", { bill_ids: ids });
      const skipped = out.skipped.map((s) => `${s.bill_id}: ${s.reason}`).join("; ");
      toast(`${out.approved.length} approved${skipped ? ". Skipped " + skipped : ""}`);
      setTimeout(() => location.reload(), 1200);
    } catch (_) { /* toast shown */ }
  });

  const samples = $("#load-samples");
  if (samples) {
    samples.addEventListener("click", async () => {
      try { await api("POST", "/samples/load"); location.reload(); } catch (_) { /* shown */ }
    });
  }
  const list = $("#bill-list");
  if (list && Number(list.dataset.reading) > 0) setTimeout(() => location.reload(), 2000);
}

// ------------------------------------------------------------ Check bill

function setUpImage(billId) {
  const img = $("#bill-image");
  let zoom = 1, turn = 0, page = 1, part = null;
  const draw = () => {
    const query = new URLSearchParams({ page: String(page) });
    if (part) query.set("part", part);
    img.src = `/api/bills/${billId}/image?${query}`;
    img.style.transform = `scale(${zoom}) rotate(${turn}deg)`;
  };
  $$("[data-zoom]").forEach((b) => b.addEventListener("click", () => {
    zoom = Math.min(6, Math.max(0.3, zoom * Number(b.dataset.zoom))); draw();
  }));
  $$("[data-rotate]").forEach((b) => b.addEventListener("click", () => { turn = (turn + 90) % 360; draw(); }));
  $$("[data-page]").forEach((b) => b.addEventListener("click", () => {
    page = Math.max(1, page + Number(b.dataset.page)); part = null; draw();
  }));
  $$("[data-whole]").forEach((b) => b.addEventListener("click", () => { part = null; draw(); }));
  img.addEventListener("error", () => { if (page > 1) { page -= 1; draw(); } });
  // Selecting a value shows the part of the page that was read for it.
  $$("[data-part][data-value]").forEach((el) => el.addEventListener("click", (e) => {
    if (e.target.closest("form, button")) return;
    part = el.dataset.part; page = 1; draw();
  }));
}

async function valueAction(billId, valueId, action, body, warningEl, card) {
  const out = await api("POST", `/api/bills/${billId}/values/${valueId}/${action}`, body);
  if (!out.saved) {
    warningEl.textContent = `${out.warning} To keep this value, write a note and press Edit.`;
    warningEl.hidden = false;
    const edit = card ? $('form[data-action="correct"]', card) : null;
    if (edit) {  // the value stays in the Edit form, so only the note is needed
      edit.new_value.value = body.new_value || "";
      edit.note.focus();
    }
    return;
  }
  location.reload();
}

function setUpValues(billId) {
  $$("article.doubt").forEach((card) => {
    const valueId = card.dataset.value;
    const warning = $(".warning", card);
    $$("form[data-action]", card).forEach((form) => form.addEventListener("submit", (e) => {
      e.preventDefault();
      const body = formData(form);
      quiet(valueAction(billId, valueId, form.dataset.action, body, warning, card));
    }));
    $$("button[data-use]", card).forEach((b) => b.addEventListener("click", () => {
      quiet(valueAction(billId, valueId, "correct", { new_value: b.dataset.use }, warning, card));
    }));
  });
  const dialog = $("#edit-dialog");
  const form = $("#edit-form");
  $$(".edit-open").forEach((b) => b.addEventListener("click", () => {
    form.value_id.value = b.dataset.value;
    $(".warning", form).hidden = true;
    dialog.showModal();
  }));
  form.addEventListener("submit", (e) => {
    e.preventDefault();
    const body = formData(form);
    const valueId = body.value_id;
    delete body.value_id;
    quiet(valueAction(billId, valueId, "correct", body, $(".warning", form)));
  });
  $$("[data-close]").forEach((b) => b.addEventListener("click", () => b.closest("dialog").close()));
  $$("form[data-flag]").forEach((f) => f.addEventListener("submit", (e) => {
    e.preventDefault();
    quiet(api("POST", `/api/bills/${billId}/flags/${f.dataset.flag}/settle`, formData(f))
      .then(() => location.reload()));
  }));
}

function setUpBottomBar(billId) {
  // Each button shows only in the states where it works, so any of them can be missing.
  const on = (sel, ev, fn) => { const el = $(sel); if (el) el.addEventListener(ev, fn); };
  on("#approve", "click", async () => {
    try {
      const out = await api("POST", `/api/bills/${billId}/approve`);
      // The message stays on the next page; the server names the next bill to review.
      sessionStorage.setItem("bb_message", out.message);
      location.href = out.next_bill ? `/bills/${out.next_bill}` : "/";
    } catch (_) { /* shown */ }
  });
  on("#reject-form", "submit", (e) => {
    e.preventDefault();
    quiet(api("POST", `/api/bills/${billId}/reject`, formData(e.target)).then(() => location.reload()));
  });
  on("#send-back", "click", async () => {
    const reason = prompt("Why is the bill sent back?", "cannot be read");
    if (!reason) return;
    try {
      const out = await api("POST", `/api/bills/${billId}/send-back`, { reason });
      $("#message-text").value = out.message;
      $("#message-dialog").showModal();
      $("#message-dialog").addEventListener("close", () => location.reload(), { once: true });
    } catch (_) { /* shown */ }
  });
  $("#copy-message").addEventListener("click", async () => {
    const text = $("#message-text");
    text.select();
    try { await navigator.clipboard.writeText(text.value); toast("Copied"); } catch (_) { toast("Select the text and copy it"); }
  });
  const copy = $("#new-copy");
  if (copy) copy.addEventListener("change", () => {
    const form = new FormData();
    form.append("file", copy.files[0], copy.files[0].name);
    quiet(api("POST", `/api/bills/${billId}/new-copy`, form).then(() => location.reload()));
  });
  const retry = $("#retry");
  if (retry) retry.addEventListener("click", () => quiet(api("POST", `/api/bills/${billId}/retry`).then(() => location.reload())));
}

function setUpCheck() {
  const root = $("#check");
  if (!root) return;
  const billId = root.dataset.bill;
  setUpImage(billId);
  setUpValues(billId);
  setUpBottomBar(billId);
  if (["UPLOADED", "READING"].includes(root.dataset.state)) setTimeout(() => location.reload(), 2000);
}

// ------------------------------------------------------------ History

function setUpHistory() {
  $$("[data-download]").forEach((b) => b.addEventListener("click", async () => {
    try {
      const blob = await api("GET", `/api/export?format=${b.dataset.download}`);
      const link = document.createElement("a");
      link.href = URL.createObjectURL(blob);
      link.download = `approved_bills.${b.dataset.download}`;
      link.click();
      URL.revokeObjectURL(link.href);
    } catch (_) { /* shown */ }
  }));
  $$("form.reopen").forEach((f) => f.addEventListener("submit", (e) => {
    e.preventDefault();
    quiet(api("POST", `/api/bills/${f.dataset.bill}/reopen`, formData(f)).then(() => location.reload()));
  }));
}

// ------------------------------------------------------------ start

showPerson();
if (!who().name) askPerson();
const carried = sessionStorage.getItem("bb_message");
if (carried) { sessionStorage.removeItem("bb_message"); toast(carried); }
checkHealth();
setInterval(checkHealth, 30000);
setUpBills();
setUpCheck();
setUpHistory();
