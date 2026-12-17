// Shared helpers: safe templates, API calls, formatting, dialogs.

export const $ = (selector, root = document) => root.querySelector(selector);
export const $$ = (selector, root = document) => [...root.querySelectorAll(selector)];
export const state = { account: null, cartCount: 0, catalogue: null, imageResult: null };

class Markup { constructor(text) { this.text = text; } toString() { return this.text; } }
const escape = (v) => String(v).replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
const render = (v) => v === null || v === undefined || v === false ? ""
  : v instanceof Markup ? v.text : Array.isArray(v) ? v.map(render).join("") : escape(v);
/** Template tag. Every value is escaped unless it was made by html`` itself. */
export const html = (parts, ...values) => new Markup(parts.reduce((out, part, i) => out + render(values[i - 1]) + part));

export async function api(method, path, body) {
  const raw = body instanceof Blob;
  let response;
  try {
    response = await fetch(path, {
      method, body: body === undefined ? undefined : raw ? body : JSON.stringify(body),
      headers: body === undefined ? {} : { "Content-Type": raw ? body.type : "application/json" } });
  } catch { throw new Error("The server cannot be reached. Check your connection and try again."); }
  const data = await response.json().catch(() => ({}));
  if (response.ok) return data;
  const error = new Error(data.error || "Something went wrong. Please try again.");
  error.code = response.status;
  throw error;
}
export const get = (path) => api("GET", path);
export const post = (path, body = {}) => api("POST", path, body);

const currency = new Intl.NumberFormat("vi-VN", { style: "currency", currency: "VND", maximumFractionDigits: 0 });
export const money = (value) => currency.format(value ?? 0);
export const when = (iso) => iso ? new Date(iso).toLocaleString("en-GB", { dateStyle: "medium", timeStyle: "short" }) : "";
export const options = (values) => Object.entries(values).map(([k, v]) => `${k}: ${v}`).join(", ");
export const photo = (name) => name ? `/images/${name}` : "/icon.svg";
export const stars = (n) => html`<span class="stars" role="img" aria-label="${n} out of 5">${"★".repeat(n)}${"☆".repeat(5 - n)}</span>`;

const LABELS = { CancellationRequested: "Cancellation requested", CancellationAccepted: "Cancellation accepted",
  AmountMismatch: "Different amount", CurrencyMismatch: "Different currency", Active: "Active", Submitted: "Waiting for review" };
const TONES = { good: ["Confirmed", "Completed", "Approved", "Active", "Resolved", "CancellationAccepted"],
  bad: ["Cancelled", "Declined", "Rejected", "Suspended", "Expired", "AmountMismatch", "CurrencyMismatch"],
  warn: ["Pending", "Submitted", "Returned", "CancellationRequested", "Open", "Processing"] };
export const label = (status) => LABELS[status] ?? status;
export const tag = (status) => html`<span class="tag ${Object.keys(TONES).find((t) => TONES[t].includes(status)) ?? ""}">${label(status)}</span>`;

export const show = (content) => { $("#main").innerHTML = String(content); };
export const empty = (title, text, action = "") => html`<div class="empty">${icon("search")}<h2>${title}</h2><p>${text}</p>${action}</div>`;

let timer;
export function toast(message) {
  const box = $("#toast");
  box.textContent = message; box.classList.add("show");
  clearTimeout(timer); timer = setTimeout(() => box.classList.remove("show"), 4500);
}

/** Run an action once, keep the button disabled meanwhile and report a failure. */
export async function busy(button, action, errorBox) {
  if (button) button.disabled = true;
  if (errorBox) errorBox.textContent = "";
  try { return await action(); }
  catch (error) { if (errorBox) errorBox.textContent = error.message; else toast(error.message); }
  finally { if (button) button.disabled = false; }
}

/** Connect a form to an action that receives its values. */
export function onSubmit(form, action) {
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    busy(event.submitter, () => action(Object.fromEntries(new FormData(form)), event.submitter), $(".error", form));
  });
}

const PATHS = { cart: "M3 4h2l2.4 11h10.2L20 7H6M9 20a1 1 0 1 0 0-2 1 1 0 0 0 0 2ZM17 20a1 1 0 1 0 0-2 1 1 0 0 0 0 2Z", orders: "M6 3h12v18l-3-2-3 2-3-2-3 2ZM9 8h6M9 12h6",
  home: "M4 11l8-7 8 7v9h-5v-6H9v6H4Z", search: "M11 18a7 7 0 1 0 0-14 7 7 0 0 0 0 14ZM20 20l-4-4", mic: "M12 3a3 3 0 0 0-3 3v6a3 3 0 0 0 6 0V6a3 3 0 0 0-3-3ZM5 11a7 7 0 0 0 14 0M12 18v3",
  photo: "M4 8h3l2-3h6l2 3h3v11H4ZM12 17a3.5 3.5 0 1 0 0-7 3.5 3.5 0 0 0 0 7Z", shop: "M4 9l1.5-5h13L20 9M4 9v11h16V9M4 9h16M9 20v-6h6v6", close: "M6 6l12 12M18 6L6 18", user: "M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8ZM5 20a7 7 0 0 1 14 0" };
export const icon = (name) => html`<svg viewBox="0 0 24 24" aria-hidden="true"><path d="${PATHS[name]}"/></svg>`;

/** Small per-account settings that stay in this browser, such as saved filters. */
export const store = {
  key: (name) => `northfield:${state.account?.accountId ?? "guest"}:${name}`,
  read(name, fallback) { try { return JSON.parse(localStorage.getItem(this.key(name))) ?? fallback; } catch { return fallback; } },
  write(name, value) { localStorage.setItem(this.key(name), JSON.stringify(value)); },
};

/** Ask for a few values in a dialog. fields: [{name, label, type, value, required, options}] */
export function askFor({ title, text = "", fields, action, danger }, submit) {
  const dialog = $("#dialog");
  dialog.innerHTML = String(html`<form class="stack"><h2>${title}</h2>${text && html`<p class="muted">${text}</p>`}
    ${fields.map((f) => html`<label>${f.label}${f.type === "textarea"
      ? html`<textarea name="${f.name}" ${f.required ? "required" : ""}>${f.value ?? ""}</textarea>`
      : f.options ? html`<select name="${f.name}">${f.options.map(([v, t]) => html`<option value="${v}" ${v === f.value ? "selected" : ""}>${t}</option>`)}</select>`
      : html`<input name="${f.name}" type="${f.type ?? "text"}" value="${f.value ?? ""}" ${f.type === "number" ? "min=0" : ""} ${f.required ? "required" : ""}>`}</label>`)}
    <p class="error" role="alert"></p>
    <div class="row"><button class="${danger ? "danger" : "primary"}">${action}</button><button type="button" data-close>Close</button></div></form>`);
  $("[data-close]", dialog).onclick = () => dialog.close();
  onSubmit($("form", dialog), async (values) => { await submit(values); dialog.close(); });
  dialog.showModal();
}

export const history = (entries) => html`<ul class="history">${entries.map((e) => html`<li><strong>${e.action}</strong>
  ${e.newState && e.newState !== e.previousState ? html`<span class="muted">to ${label(e.newState)}</span>` : ""}
  <div class="small muted">${when(e.at)}, ${e.actor.split(",")[0]}</div>${e.reason && html`<div class="small">${e.reason}</div>`}</li>`)}</ul>`;

export const caseBody = (c) => html`<dl class="facts"><div><dt>Request</dt><dd class="pre">${c.reason}</dd></div>
  ${c.evidence && html`<div><dt>Evidence</dt><dd class="pre">${c.evidence}</dd></div>`}
  ${c.sellerResponse && html`<div><dt>Seller reply</dt><dd class="pre">${c.sellerResponse}</dd></div>`}
  ${c.decision && html`<div><dt>Decision</dt><dd class="pre">${c.decision}</dd></div>`}</dl>
  <details><summary>Case history</summary>${history(c.history)}</details>`;
