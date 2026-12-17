// Administrator, support staff and manager pages.
import { $, $$, askFor, caseBody, empty, get, history, html, label, money, onSubmit, options, photo, post, show, state, tag, toast, when } from "./core.js";

const reason = (required) => ({ name: "reason", label: required ? "Reason" : "Note (optional)", type: "textarea", required });

export async function revisions({ alive, reload }) {
  const { revisions: list } = await get("/api/staff/revisions");
  if (!alive()) return;
  show(html`<h1>Listings to review</h1><p class="lead">Check the facts, options and photos. Approval publishes them to customers.</p>${list.length ? list.map((r) => html`<section class="panel">
    <div class="row between"><h2>${r.facts.name}</h2><span class="muted">${r.kind}, version ${r.version}</span></div><p class="muted">${r.shopName}, sent ${when(r.submittedAt)}${r.published ? `. Now on sale as ${r.currentName}` : ""}</p>
    <div class="photos">${r.images.map((i) => html`<img src="${photo(i)}" alt="">`)}</div><p style="margin-top:12px">${r.facts.description}</p>
    <div class="two"><dl class="facts">${Object.entries(r.labels).filter(([k]) => r.facts[k] !== null && r.facts[k] !== "").map(([k, name]) => html`<div><dt>${name}</dt><dd>${r.facts[k] === true ? "Yes" : r.facts[k] === false ? "No" : r.facts[k]}</dd></div>`)}</dl>
      <div class="table"><table><thead><tr><th>SKU</th><th>Option</th><th>Sale</th><th class="right">Price</th></tr></thead><tbody>${r.variants.map((v) => html`<tr><td>${v.sku}</td><td>${options(v.optionValues)}</td><td>${v.saleStatus}</td><td class="right num">${money(v.price)}</td></tr>`)}</tbody></table></div></div>
    <div class="row" style="margin-top:18px"><button class="primary" data-id="${r.revisionId}" data-decision="Approved">Approve</button><button data-id="${r.revisionId}" data-decision="Returned">Return for changes</button>
      <button class="danger" data-id="${r.revisionId}" data-decision="Rejected">Reject</button></div></section>`) : empty("Nothing waits for review", "New and changed listings appear here.")}`);
  decisions("/api/staff/revisions", reload);
}

export async function shops({ alive, reload }) {
  const { shops: list } = await get("/api/staff/shops");
  if (!alive()) return;
  const actions = (s) => s.status === "Submitted" ? [["Approved", "Approve"], ["Returned", "Return"], ["Rejected", "Reject"]]
    : s.status === "Approved" ? [s.saleStatus === "Suspended" ? ["Approved", "Restore sales"] : ["Suspended", "Suspend"]] : [];
  show(html`<h1>Shops</h1><p class="lead">A suspended shop leaves the catalogue at once. Its paid orders stay unchanged.</p><div class="table"><table><thead><tr><th>Shop</th><th>Contact</th><th>Application</th><th>Sales</th><th>Last note</th><th></th></tr></thead><tbody>
    ${list.map((s) => html`<tr><td><strong>${s.shopName}</strong><div class="small muted">${s.pickupAddress}</div></td><td>${s.contactDetail}</td><td>${tag(s.status)}</td><td>${tag(s.saleStatus)}</td><td>${s.reviewReason}</td>
      <td><div class="row">${actions(s).map(([d, text]) => html`<button data-id="${s.shopId}" data-decision="${d}" class="${d === "Approved" ? "primary" : ["Rejected", "Suspended"].includes(d) ? "danger" : ""}">${text}</button>`)}</div></td></tr>`)}</tbody></table></div>`);
  decisions("/api/staff/shops", reload);
}

function decisions(path, reload) {
  $$("[data-decision]").forEach((b) => b.onclick = () => {
    const decision = b.dataset.decision, approve = decision === "Approved";
    askFor({ title: `${b.textContent}?`, action: b.textContent, danger: !approve, fields: [reason(!approve)] },
      async (v) => { await post(`${path}/${b.dataset.id}/review`, { decision, ...v }); toast("The decision is saved."); reload(); });
  });
}

export async function accounts({ alive, reload }) {
  const { accounts: list } = await get("/api/staff/accounts");
  if (!alive()) return;
  show(html`<h1>Accounts</h1><p class="lead">Each staff role opens only its own work area.</p><div class="table"><table><thead><tr><th>Name</th><th>Email</th><th>Profiles</th><th>Staff role</th><th>Status</th><th></th></tr></thead><tbody>
    ${list.map((a) => html`<tr><td><strong>${a.displayName}</strong></td><td>${a.email}</td><td>${[a.customer && "Customer", a.seller && "Seller"].filter(Boolean).join(", ") || "None"}</td><td>${a.role ?? "None"}</td><td>${tag(a.status)}</td>
    <td>${a.accountId !== state.account.accountId && html`<div class="row"><button data-role="${a.accountId}">Change role</button><button class="${a.status === "Active" ? "danger" : ""}" data-status="${a.accountId}">${a.status === "Active" ? "Suspend" : "Restore"}</button></div>`}</td></tr>`)}</tbody></table></div>`);
  const find = (id) => list.find((a) => a.accountId === +id), save = async (id, body) => { await post(`/api/staff/accounts/${id}`, body); toast("The account was updated."); reload(); };
  $$("[data-role]").forEach((b) => b.onclick = () => { const a = find(b.dataset.role); askFor({ title: `Staff role of ${a.displayName}`, action: "Save role", fields: [{ name: "role", label: "Role", value: a.role ?? "",
    options: [["", "No staff access"], ...["Administrator", "Support Staff", "Manager"].map((r) => [r, r])] }, reason(true)] }, (v) => save(a.accountId, v)); });
  $$("[data-status]").forEach((b) => b.onclick = () => { const a = find(b.dataset.status), active = a.status === "Active"; askFor({ title: `${b.textContent} ${a.displayName}?`, action: b.textContent, danger: active, fields: [reason(true)] },
    (v) => save(a.accountId, { status: active ? "Suspended" : "Active", ...v })); });
}

export async function cases({ alive, reload }) {
  const { cases: list } = await get("/api/staff/cases");
  if (!alive()) return;
  const open = (c) => ["Open", "CancellationRequested"].includes(c.status);
  list.sort((a, b) => open(b) - open(a) || b.caseId - a.caseId);
  show(html`<h1>Support cases</h1><p class="lead">${list.filter(open).length} waiting for a decision</p>${list.length ? list.map((c) => html`<section class="panel"><div class="row between"><h2>Case ${c.caseId}</h2>${tag(c.status)}</div>
    <p class="muted">Order ${c.order.orderCode} from ${c.order.shopName}, ${money(c.order.total)}, for ${c.order.customerName}. ${tag(c.order.status)}</p><details><summary>Order, payment and progress</summary><div class="two"><dl class="facts">${c.order.items.map((i) => html`<div><dt>${i.quantity} × ${i.sku}</dt><dd>${i.name}, ${money(i.amount)}</dd></div>`)}
      <div><dt>Ordered</dt><dd>${when(c.order.createdAt)}</dd></div><div><dt>Deliver to</dt><dd>${c.order.customerName}, ${c.order.receiverPhone}, ${c.order.address}</dd></div>
      <div><dt>Payment</dt><dd>${c.order.payment && html`${tag(c.order.payment.status)} ${money(c.order.payment.amount)}, ${c.order.payment.method}<br><span class="small muted">${c.order.payment.providerReference}</span>`}</dd></div></dl>${history(c.order.history)}</div></details>${caseBody(c)}
    ${open(c) && html`<div class="row" style="margin-top:14px">${c.status === "CancellationRequested" ? html`<button class="primary" data-case="${c.caseId}" data-to="CancellationAccepted">Accept cancellation</button>` : html`<button class="primary" data-case="${c.caseId}" data-to="Resolved">Resolve</button>`}
      <button data-case="${c.caseId}" data-to="RequestEvidence">Ask for evidence</button><button class="danger" data-case="${c.caseId}" data-to="Rejected">Reject</button></div>`}</section>`) : empty("No cases", "Customer requests appear here.")}`);
  $$("[data-case]").forEach((b) => b.onclick = () => askFor({ title: `${b.textContent}?`, action: b.textContent, danger: b.dataset.to === "Rejected", fields: [reason(true)] },
    async (v) => { await post(`/api/staff/cases/${b.dataset.case}/decision`, { decision: b.dataset.to, ...v }); toast("The decision is saved."); reload(); }));
}

export const report = (context) => reportPage(context, "/api/staff/report", "Marketplace report", true);

export async function reportPage({ query, alive }, path, title, manager) {
  const day = (offset) => new Date(Date.now() - offset * 864e5).toISOString().slice(0, 10);
  const values = { from: day(29), to: day(0), kind: "", shopId: "", below: "5", ...Object.fromEntries(query) };
  const parameters = new URLSearchParams(values), r = await get(`${path}?${parameters}`);
  const shops = manager ? [...new Map((await get("/api/search")).products.map((p) => [p.shopId, p.shopName]))] : [];
  if (!alive()) return;
  const measure = (name, text, value) => html`<div><span>${text}</span><strong>${value}</strong><p class="small muted">${r.definitions[name]}</p></div>`;
  const table = (caption, rows, format) => html`<div class="table"><table><caption>${caption}</caption><tbody>${Object.keys(rows).length ? Object.entries(rows).map(([k, v]) => html`<tr><td>${label(k)}</td><td class="right num">${format(v)}</td></tr>`) : html`<tr><td class="muted">No data in this period</td></tr>`}</tbody></table></div>`;
  show(html`<h1>${title}</h1><form class="row" style="align-items:end;margin:16px 0 24px"><label>From<input type="date" name="from" value="${values.from}" required></label><label>To<input type="date" name="to" value="${values.to}" required></label>
    <label>Product kind<select name="kind"><option value="">All kinds</option>${Object.keys(state.catalogue.kinds).map((k) => html`<option ${k === values.kind ? "selected" : ""}>${k}</option>`)}</select></label>
    ${manager && html`<label>Shop<select name="shopId"><option value="">All shops</option>${shops.map(([id, name]) => html`<option value="${id}" ${String(id) === values.shopId ? "selected" : ""}>${name}</option>`)}</select></label>`}
    <label>Low stock below<input type="number" min="0" name="below" value="${values.below}" style="width:120px"></label><button class="primary">Show report</button>${manager && html`<a class="button" href="/api/staff/report.csv?${parameters}" download>Download CSV</a>`}<p class="error" role="alert"></p></form>
    <div class="measures">${measure("orderCount", "Orders", r.orderCount)}${measure("completedSales", "Completed sales", money(r.completedSales))}${measure("appliedPaymentTotal", "Payments applied to orders", money(r.appliedPaymentTotal))}
      ${measure("unappliedVerifiedTotal", "Verified but not applied", money(r.unappliedVerifiedTotal))}${measure("pendingPayments", "Pending payments", r.pendingPayments.length)}${measure("openCases", "Open cases", r.openCases)}</div>
    <div class="two" style="gap:40px;margin-bottom:36px">${table("Orders by status", r.ordersByStatus, String)}${table("Completed sales by shop", r.salesByShop, money)}${table("Completed sales by kind", r.salesByKind, money)}</div>
    <div class="table"><table><caption>Low availability</caption><thead><tr><th>Product</th><th>Shop</th><th>SKU</th><th class="right">Available</th></tr></thead><tbody>${r.lowAvailability.map((s) => html`<tr><td>${s.name}</td><td>${s.shopName}</td><td>${s.sku}</td><td class="right num">${s.available}</td></tr>`)}</tbody></table></div>
    <div class="table" style="margin-top:36px"><table><caption>Payments</caption><thead><tr><th>Reference</th><th>Last update</th><th>Result</th><th>Applied</th><th class="right">Amount</th></tr></thead><tbody>${[...r.pendingPayments, ...r.payments].map((p) => html`<tr><td>${p.providerReference}</td><td>${when(p.updatedAt)}</td><td>${tag(p.status)}</td><td>${p.applied ? "Yes" : "No"}</td><td class="right num">${money(p.amount)}</td></tr>`)}</tbody></table></div>`);
  onSubmit($("#main form"), async (v) => { location.hash = `${location.hash.split("?")[0]}?${new URLSearchParams(v)}`; });
}
