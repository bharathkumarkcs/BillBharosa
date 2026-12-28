// BillBharosa pages. Plain JavaScript, no build step (BRD 5).
// Text from a bill is only ever put on the page with textContent, never as HTML.
"use strict";

const $ = (sel, root = document) => root.querySelector(sel);
const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));

// ------------------------------------------------------------ person (no login)

// No login: every visitor works as "Guest". History records "Guest". Guest has the
// manager role, so every action can be tried, reopening a decided bill included.
function who() {
  return { name: "Guest", role: "manager" };
}

function showPerson() {
  $$(".manager-only").forEach((el) => { el.hidden = who().role !== "manager"; });
}

// ------------------------------------------------------------ light or dark look

$("#theme-button").addEventListener("click", () => {
  const root = document.documentElement;
  root.dataset.theme = root.dataset.theme === "dark" ? "light" : "dark";
  localStorage.setItem("bb_theme", root.dataset.theme);
});

// ------------------------------------------------------------ talking to the API

function toast(text, bad = false) {
  const el = $("#toast");
  // An open dialog covers the page, so the message has to be inside it to be seen and heard.
  ($("dialog[open]") || document.body).append(el);
  el.textContent = text;
  el.className = bad ? "toast bad" : "toast";
  el.hidden = false;
  clearTimeout(toast.timer);
  toast.timer = setTimeout(() => { el.hidden = true; }, 6000);
}

async function api(method, path, body) {
  const p = who();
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

// ------------------------------------------------------------ dialogs

function setUpDialogs() {
  $$("[data-dialog]").forEach((b) => b.addEventListener("click", () => $(`#${b.dataset.dialog}`).showModal()));
  $$("[data-close]").forEach((b) => b.addEventListener("click", () => b.closest("dialog").close()));
}

// ------------------------------------------------------------ reading steps

const READ_STEPS = ["waiting", "read 1", "read 2", "zoom read", "checking"];
const POLL_MS = 1500;

function showStep(root, progress) {
  const steps = $(".steps", root);
  if (steps) steps.dataset.step = String(Math.max(0, READ_STEPS.indexOf(progress)));
}

function setText(el, text) {  // a live region speaks only when its text really changes
  if (el && el.textContent !== text) el.textContent = text;
}

function isBusy() {  // never reload under a person who is typing, choosing or uploading
  const el = document.activeElement;
  return Boolean($("dialog[open]") || $("#upload-busy:not([hidden])")
    || (el && el.matches("input:not([type=file]), select, textarea")));
}

async function pollUntil(isDone) {
  let done = false;
  try { done = await isDone(); } catch (_) { /* the app may be restarting: try again */ }
  if (done && !isBusy()) { location.reload(); return; }
  setTimeout(() => pollUntil(isDone), POLL_MS);
}

async function getJson(path) {
  const response = await fetch(path);
  if (!response.ok) throw new Error(`Error ${response.status}`);
  return response.json();
}

// ------------------------------------------------------------ bill details under its row

function el(tag, cls, text) {  // text only, never HTML
  const node = document.createElement(tag);
  if (cls) node.className = cls;
  if (text !== undefined && text !== null) node.textContent = String(text);
  return node;
}

const RUPEES = new Intl.NumberFormat("en-IN", { style: "currency", currency: "INR" });
function money(text) {
  const n = Number(String(text || "").replace(/[,₹\s]/g, ""));
  return text && Number.isFinite(n) ? RUPEES.format(n) : (text || "—");
}

const MONEY_FIELD = /total|amount|taxable_value|cgst|sgst|igst|discount|charges|round_off/;

function fieldWords(field, itemNo) {
  let name = itemNo ? `Item ${itemNo}: ${field.replace("line_items[].", "")}` : field;
  [["totals.", ""], ["supplier.", "Supplier "], ["buyer.", "Buyer "], ["_", " "]]
    .forEach(([a, b]) => { name = name.split(a).join(b); });
  name = name.replace(/\b(cgst|sgst|igst|gstin)\b/gi, (w) => w.toUpperCase());
  return name.charAt(0).toUpperCase() + name.slice(1);
}

function labelOf(v) {
  if (v.human_status === "CONFIRMED" || v.human_status === "CORRECTED") return "accept";
  if (v.human_status === "UNREADABLE") return "unreadable";
  if (v.status === "abstain" && !v.needed && v.reason_code !== "UNREADABLE") return "missing";
  if (v.status === "abstain") return "unreadable";
  return v.status === "accept" ? "accept" : "review";
}

const CHECK_GROUPS = [["M", "Maths"], ["G", "GST rules"], ["D", "Dates"], ["S", "Safety"]];

function checkGroups(checks) {
  return CHECK_GROUPS.map(([prefix, name]) => {
    const ran = checks.filter((c) => c.rule_id.startsWith(prefix) && c.result !== "not_applicable");
    return { name, ran: ran.length, passed: ran.filter((c) => c.result === "pass").length };
  }).filter((g) => g.ran);
}

function iconEl(name) { const i = el("span", `i i-${name}`); i.setAttribute("aria-hidden", "true"); return i; }

// One fact with a small coloured icon tile, as on the Key facts grid.
function keyFact(iconName, tone, label, value, mono) {
  const box = el("div", "kfact");
  const tile = el("span", `kf-tile ${tone}`); tile.append(iconEl(iconName));
  const text = el("div", "kf-text");
  text.append(el("span", "kf-label", label), el("span", mono ? "kf-value mono" : "kf-value", value || "—"));
  box.append(tile, text);
  return box;
}

// The bill's journey as a vertical stepper: done steps are green, the rest wait.
function journey(bill, doubtful) {
  const read = !["UPLOADED", "READING"].includes(bill.state) && bill.state !== "FAILED";
  const settled = read && !doubtful;
  const failed = bill.state === "FAILED";
  const steps = [
    ["Received", true], [failed ? "Could not be read" : "Read twice by Patram", read], ["Zoomed on doubt", read],
    ["Checked by code", read],
    [!read ? "Settle values" : doubtful ? `Settle ${doubtful} value${doubtful === 1 ? "" : "s"}` : "Every value settled", settled],
    [bill.state === "REJECTED" ? "Rejected" : bill.state === "SENT_BACK" ? "Sent back" : "Approved", bill.state === "APPROVED"],
  ];
  const list = el("ol", "vsteps");
  let current = false;
  steps.forEach(([words, done]) => {
    const li = el("li", done ? "done" : (!current ? (failed ? "now bad" : "now") : ""));
    if (!done) current = true;
    li.append(el("span", "vdot"), el("span", "", words));
    list.append(li);
  });
  return list;
}

function buildPeek(bill) {
  const one = {};
  bill.values.filter((v) => v.item_no === null)
    .forEach((v) => { one[v.field] = v.human_status === "CORRECTED" ? v.final_value : v.value; });
  const items = new Set(bill.values.filter((v) => v.item_no !== null).map((v) => v.item_no)).size;
  const counts = { accept: 0, review: 0, missing: 0, unreadable: 0 };
  bill.values.forEach((v) => { counts[labelOf(v)] += 1; });
  const doubtful = bill.values.filter((v) => v.needed && labelOf(v) !== "accept" && labelOf(v) !== "missing");
  const groups = checkGroups(bill.checks);

  const grid = el("div", "peek-grid");
  // 1. Journey
  const left = el("section", "peek-col");
  left.append(el("h3", "kicker", "Journey"), journey(bill, doubtful.length));
  // 2. Key facts
  const mid = el("section", "peek-col");
  const facts = el("div", "kfacts");
  facts.append(
    keyFact("person", "violet", "Supplier", one["supplier.name"]),
    keyFact("person", "teal", "Buyer", one["buyer.name"]),
    keyFact("lock", "blue", "Supplier GSTIN", one["supplier.gstin"], true),
    keyFact("bill", "amber", "Bill number", one.invoice_number),
    keyFact("clock", "rose", "Bill date", one.invoice_date),
    keyFact("page", "green", "Items · place of supply", `${items} · ${one.place_of_supply || "—"}`),
  );
  mid.append(el("h3", "kicker", "Key facts"), facts);
  // 3. Amounts and what was found
  const right = el("section", "peek-col");
  right.append(el("h3", "kicker", "Amounts and checks"));
  const grand = el("div", "grand");
  grand.append(el("span", "", "Grand total"), el("strong", "", money(one["totals.grand_total"])));
  right.append(grand);
  [["Taxable value", "totals.taxable_value"], ["CGST", "totals.cgst"], ["SGST", "totals.sgst"], ["IGST", "totals.igst"]]
    .forEach(([label, key]) => {
      if (one[key] && Number(String(one[key]).replace(/[,₹\s]/g, "")) !== 0) {
        const row = el("div", "money-row"); row.append(el("span", "", label), el("span", "", money(one[key]))); right.append(row);
      }
    });
  const bar = el("div", "label-bar"); bar.setAttribute("aria-hidden", "true");
  const legend = el("ul", "legend");
  [["accept", "accepted"], ["review", "to review"], ["missing", "not on bill"], ["unreadable", "can't read"]].forEach(([key, words]) => {
    if (!counts[key]) return;
    const part = el("i", `seg ${key}`); part.style.flexGrow = counts[key]; bar.append(part);
    const li = el("li", key); li.append(el("b", "", counts[key]), document.createTextNode(` ${words}`)); legend.append(li);
  });
  const chips = el("div", "chip-row");
  groups.forEach((g) => {
    const chip = el("span", `mini-chip ${g.passed === g.ran ? "ok" : "bad"}`);
    chip.append(iconEl(g.passed === g.ran ? "check" : "warn"), document.createTextNode(` ${g.name} ${g.passed}/${g.ran}`));
    chips.append(chip);
  });
  right.append(bar, legend, chips);
  // A bill that was never read has no facts or amounts to show, only its journey.
  if (["FAILED", "UPLOADED", "READING"].includes(bill.state)) grid.append(left);
  else grid.append(left, mid, right);

  // What to do next
  const next = el("section", "peek-next");
  next.append(el("h3", "kicker", "What to do next"));
  if (bill.state === "FAILED") {
    next.append(el("p", "next-line bad", bill.last_error || "The bill could not be read. Open it and try again."));
  } else if (doubtful.length) {
    const list = el("ol", "next-list");
    doubtful.slice(0, 3).forEach((v) => {
      const li = el("li");
      const isMoney = MONEY_FIELD.test(v.field) && !/gst_rate/.test(v.field);
      li.append(el("span", "", `Check ${fieldWords(v.field, v.item_no)}`), el("b", "", isMoney ? money(v.value) : (v.value || "—")));
      list.append(li);
    });
    next.append(list);
    if (doubtful.length > 3) next.append(el("p", "muted", `and ${doubtful.length - 3} more in the full view`));
  } else if (bill.state === "READY") {
    next.append(el("p", "next-line ok", "Every needed value is settled. Approve it."));
  } else {
    next.append(el("p", "next-line ok", "Nothing to do right now."));
  }
  const open = el("a", "button go", doubtful.length ? "Review in full view" : "Open bill");
  open.append(iconEl("right"));
  open.href = `/bills/${encodeURIComponent(bill.bill_id)}`;
  next.append(open);

  const box = el("div", "peek-inner");
  box.append(grid, next);
  return box;
}

// ------------------------------------------------------------ the bill picture, only when asked

function openPicture(billId, name) {
  const dialog = $("#picture-dialog");
  $("#picture-title").textContent = name || "Bill picture";
  $("#picture-img").src = `/api/bills/${encodeURIComponent(billId)}/image`;
  dialog.showModal();
}
$$("[data-view-bill]").forEach((b) => b.addEventListener("click", () => openPicture(b.dataset.viewBill, b.dataset.name)));

async function togglePeek(group) {
  const button = $(".peek-toggle", group);
  const row = $(".peek-row", group);
  const open = button.getAttribute("aria-expanded") !== "true";
  button.setAttribute("aria-expanded", String(open));
  group.classList.toggle("open", open);
  row.hidden = !open;
  if (!open || row.dataset.loaded) return;
  const peek = $(".peek", row);
  peek.replaceChildren(el("p", "muted peek-loading", "Loading the details…"));
  try {
    const bill = await api("GET", `/api/bills/${encodeURIComponent(group.dataset.bill)}`);
    peek.replaceChildren(buildPeek(bill));
    row.dataset.loaded = "1";
  } catch (_) {
    peek.replaceChildren(el("p", "warning", "The details cannot be shown right now."));
  }
}

$$(".bill-group").forEach((group) => {
  $(".bill-row", group).addEventListener("click", (event) => {
    if (event.target.closest("a, input, select, [data-view-bill]") || (event.target.closest("button") && !event.target.closest(".peek-toggle"))) return;
    togglePeek(group);
  });
});
// A link ending in #bill-b_0001 opens that bill's details at once.
const linked = location.hash.startsWith("#bill-") && $$(".bill-group").find((g) => `#bill-${g.dataset.bill}` === location.hash);
if (linked) togglePeek(linked);
const pageSize = $("#page-size");
if (pageSize) pageSize.addEventListener("change", () => pageSize.form.submit());

function followList() {
  const rows = $$("[data-reading-bill]");
  if (!rows.length) return;
  pollUntil(async () => {
    const found = await getJson("/api/bills?state=READING");
    const now = new Map(found.bills.map((b) => [b.bill_id, b.progress || "waiting"]));
    rows.forEach((row) => {
      const step = now.get(row.dataset.readingBill);
      if (!step) return;
      showStep(row, step);
      setText($("small", row), step);
    });
    setText($("#reading-news"), `${found.total} bill${found.total === 1 ? "" : "s"} still being read`);
    return rows.some((row) => !now.has(row.dataset.readingBill));
  });
}

function followBill(billId) {
  pollUntil(async () => {
    const bill = await getJson(`/api/bills/${billId}`);
    if (!["UPLOADED", "READING"].includes(bill.state)) return true;
    showStep($("#reading-steps"), bill.progress || "waiting");
    setText($("#top-words"), `Reading: ${bill.progress || "waiting"}`);
    return false;
  });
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
    const busy = $("#upload-busy");
    $("#upload-words").textContent = `Uploading ${chosen.length} file${chosen.length === 1 ? "" : "s"}…`;
    busy.hidden = false;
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
      const n = out.bills.length;
      toast(n ? `${n} bill${n === 1 ? "" : "s"} uploaded. Reading now.` : "No bill was uploaded. The reasons are shown below.", !n);
      setTimeout(() => location.reload(), out.refused.length ? 6000 : 500);
    } catch (_) { /* toast shown */ }
    busy.hidden = true;
    input.value = "";  // the same file can be chosen again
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
    $("#approve-words").textContent = `${ids.length} ready bill${ids.length === 1 ? "" : "s"} with a total of ${indianMoney(total)}.`;
    $("#approve-dialog").showModal();
  });
  $("#approve-yes").addEventListener("click", async (e) => {
    const ids = all.dataset.ids.split(",").filter(Boolean);
    const yes = e.currentTarget;
    yes.disabled = true;  // one click, one request
    try {
      const out = await api("POST", "/api/bills/approve-ready", { bill_ids: ids });
      const skipped = out.skipped.map((s) => `${s.bill_id}: ${s.reason}`).join("; ");
      toast(`${out.approved.length} approved${skipped ? ". Skipped " + skipped : ""}`);
      setTimeout(() => location.reload(), 1200);
    } catch (_) { yes.disabled = false; }
  });

  const samples = $("#load-samples");
  if (samples) {
    samples.addEventListener("click", async () => {
      samples.disabled = true;
      samples.textContent = "Loading the sample bills…";
      try { await api("POST", "/samples/load"); location.replace("/app"); } catch (_) { samples.disabled = false; }
    });
    // "Try it" on the front page lands here with ?demo=1: load the samples at once.
    if (new URLSearchParams(location.search).get("demo") === "1") samples.click();
  } else if (new URLSearchParams(location.search).get("demo") === "1") {
    history.replaceState(null, "", "/app");
  }
  followList();
}

// ------------------------------------------------------------ Check bill

const PART_WORDS = { header: "Top part", items: "Items part", totals: "Totals part" };

function setUpImage(billId) {
  const img = $("#bill-image");
  const frame = $("#image-frame");
  const stage = $("#image-stage");
  const next = $('[data-page="1"]');
  let zoom = 1, turn = 0, page = 1, part = null;

  // The stage takes the size of the turned picture, so every part of it can be scrolled to.
  const layout = () => {
    if (!img.naturalWidth) return;
    const onSide = turn % 180 !== 0;
    const ratio = img.naturalHeight / img.naturalWidth;
    const across = frame.clientWidth * zoom;
    const width = onSide ? across / ratio : across;
    img.style.width = `${width}px`;
    img.style.setProperty("--turn", `${turn}deg`);
    stage.style.width = `${across}px`;
    stage.style.height = `${onSide ? width : width * ratio}px`;
  };
  const load = () => {
    const query = new URLSearchParams({ page: String(page) });
    if (part) query.set("part", part);
    $("#image-problem").hidden = true;
    stage.hidden = false;
    img.src = `/api/bills/${billId}/image?${query}`;
    $("#showing").textContent = part ? PART_WORDS[part] : `Page ${page}`;
    $('[data-page="-1"]').disabled = page === 1;
  };
  const zoomBy = (factor) => {
    const before = zoom;
    zoom = Math.min(6, Math.max(0.3, zoom * factor));
    const midX = frame.scrollLeft + frame.clientWidth / 2;
    const midY = frame.scrollTop + frame.clientHeight / 2;
    layout();
    frame.scrollLeft = midX * (zoom / before) - frame.clientWidth / 2;
    frame.scrollTop = midY * (zoom / before) - frame.clientHeight / 2;
  };

  $$("[data-zoom]").forEach((b) => b.addEventListener("click", () => zoomBy(Number(b.dataset.zoom))));
  $("[data-rotate]").addEventListener("click", () => { turn = (turn + 90) % 360; layout(); });
  $$("[data-page]").forEach((b) => b.addEventListener("click", () => {
    page = Math.max(1, page + Number(b.dataset.page));
    if (Number(b.dataset.page) < 0) next.disabled = false;
    part = null;
    load();
  }));
  $("[data-whole]").addEventListener("click", () => { part = null; zoom = 1; turn = 0; load(); layout(); });
  img.addEventListener("load", layout);
  img.addEventListener("error", () => {
    if (page > 1) { page -= 1; next.disabled = true; load(); toast("This is the last page"); return; }
    stage.hidden = true;
    $("#image-problem").hidden = false;
  });
  new ResizeObserver(layout).observe(frame);
  $('[data-page="-1"]').disabled = true;
  layout();

  // Drag with the mouse to move the picture. Touch screens scroll it by themselves.
  frame.addEventListener("pointerdown", (e) => {
    if (e.pointerType !== "mouse" || e.button !== 0 || e.target === frame) return;
    const from = { x: e.clientX, y: e.clientY, left: frame.scrollLeft, top: frame.scrollTop };
    const move = (m) => {
      frame.scrollLeft = from.left - (m.clientX - from.x);
      frame.scrollTop = from.top - (m.clientY - from.y);
    };
    const stop = () => {
      frame.classList.remove("dragging");
      removeEventListener("pointermove", move);
      removeEventListener("pointerup", stop);
      removeEventListener("pointercancel", stop);
    };
    frame.classList.add("dragging");
    addEventListener("pointermove", move);
    addEventListener("pointerup", stop);
    addEventListener("pointercancel", stop);
  });

  // Selecting a value shows the part of the page that was read for it.
  $$("[data-part][data-value]").forEach((el) => el.addEventListener("click", (e) => {
    const show = e.target.closest("[data-show]");
    if (!show && e.target.closest("form, button")) return;
    $$(".selected").forEach((old) => old.classList.remove("selected"));
    el.classList.add("selected");
    part = el.dataset.part; page = 1; zoom = 1; load(); layout();
    frame.scrollTo(0, 0);
    // On a phone the picture is above the values, so the button also goes up to it.
    if (show && frame.getBoundingClientRect().bottom < 80) $(".image-side").scrollIntoView();
  }));
}

function openAction(card, action) {
  $$("form[data-action]", card).forEach((f) => { f.hidden = f.dataset.action !== action; });
  $$("[data-open]", card).forEach((b) => b.setAttribute("aria-expanded", String(b.dataset.open === action)));
  const form = action && $(`form[data-action="${action}"]`, card);
  if (form) $("input", form).focus();
}

async function valueAction(billId, valueId, action, body, warningEl, card) {
  const out = await api("POST", `/api/bills/${billId}/values/${valueId}/${action}`, body);
  if (!out.saved) {
    warningEl.textContent = `${out.warning} To keep this value, write a note and save it again.`;
    warningEl.hidden = false;
    const edit = card ? $('form[data-action="correct"]', card) : null;
    if (edit) {  // the value stays in the Edit form, so only the note is needed
      openAction(card, "correct");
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
    $$("[data-open]", card).forEach((b) => b.addEventListener("click", () => {
      openAction(card, b.getAttribute("aria-expanded") === "true" ? null : b.dataset.open);
    }));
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
    form.reset();
    form.value_id.value = b.dataset.value;
    $("#edit-title").textContent = `Edit ${b.dataset.name}`;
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
      location.href = out.next_bill ? `/bills/${out.next_bill}` : "/app";
    } catch (_) { /* shown */ }
  });
  on("#reject-form", "submit", (e) => {
    e.preventDefault();
    quiet(api("POST", `/api/bills/${billId}/reject`, formData(e.target)).then(() => location.reload()));
  });
  on("#sendback-form", "submit", async (e) => {
    e.preventDefault();
    try {
      const out = await api("POST", `/api/bills/${billId}/send-back`, formData(e.target));
      $("#sendback-dialog").close();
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
    if (!copy.files.length) return;
    const form = new FormData();
    form.append("file", copy.files[0], copy.files[0].name);
    quiet(api("POST", `/api/bills/${billId}/new-copy`, form).then(() => location.reload()));
  });
  const retry = $("#retry");
  if (retry) retry.addEventListener("click", () => quiet(api("POST", `/api/bills/${billId}/retry`).then(() => location.reload())));
}

// The picture stays hidden until "View bill" or "Show on bill" is pressed.
function setUpPictureToggle(root) {
  const button = $("#toggle-picture");
  const show = (on) => {
    root.classList.toggle("no-picture", !on);
    button.setAttribute("aria-expanded", String(on));
    $("span", button).textContent = on ? "Hide bill" : "View bill";
  };
  button.addEventListener("click", () => {
    const on = root.classList.contains("no-picture");
    show(on);
    if (on) root.scrollIntoView({ behavior: "smooth", block: "start" });
  });
  $("#hide-picture").addEventListener("click", () => show(false));
  $$("[data-show]", root).forEach((b) => b.addEventListener("click", () => show(true), { capture: true }));
}

function setUpCheck() {
  const root = $("#check");
  if (!root) return;
  const billId = root.dataset.bill;
  setUpPictureToggle(root);
  setUpImage(billId);
  setUpValues(billId);
  setUpBottomBar(billId);
  if (["UPLOADED", "READING"].includes(root.dataset.state)) followBill(billId);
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

setUpDialogs();
showPerson();
const carried = sessionStorage.getItem("bb_message");
if (carried) { sessionStorage.removeItem("bb_message"); toast(carried); }
checkHealth();
setInterval(checkHealth, 30000);
setUpBills();
setUpCheck();
setUpHistory();
