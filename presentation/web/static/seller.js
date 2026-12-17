// Seller workspace.
import { $, $$, api, askFor, busy, caseBody, empty, get, history, html, money, onSubmit, options, photo, post, show, state, tag, toast, when } from "./core.js";
import { reportPage } from "./staff.js";

export async function home({ alive, reload }) {
  const { shop } = await get("/api/seller/shop");
  if (!alive()) return;
  const [stock, orders, cases] = shop?.canSell ? await Promise.all([get("/api/seller/stock?below=5"), get("/api/seller/orders"), get("/api/seller/cases")]) : [];
  if (!alive()) return;
  const waiting = (list, states) => list.filter((x) => states.includes(x.status)).length;
  const editable = !shop || ["Returned", "Submitted"].includes(shop.status);
  show(html`<h1>${shop?.shopName ?? "Open your shop"}</h1>${shop ? html`<p class="row">${tag(shop.status)} ${shop.status === "Approved" && html`<span class="muted">Sales:</span> ${tag(shop.saleStatus)}`}</p>`
      : html`<p class="lead">Send your shop details. An administrator reviews them before you can sell.</p>`}
    ${shop?.reviewReason && html`<p class="notice"><strong>Administrator note:</strong> ${shop.reviewReason}</p>`}
    ${stock && html`<div class="measures"><a class="measure" href="#/seller/orders"><span>Orders to prepare</span><strong>${waiting(orders.orders, ["Confirmed"])}</strong></a><a class="measure" href="#/seller/orders"><span>In processing</span><strong>${waiting(orders.orders, ["Processing"])}</strong></a>
      <a class="measure" href="#/seller/stock?below=5"><span>Options with fewer than 5 units</span><strong>${stock.stock.length}</strong></a><a class="measure" href="#/seller/cases"><span>Open cases</span><strong>${waiting(cases.cases, ["Open", "CancellationRequested"])}</strong></a></div>`}
    ${editable ? html`<form class="stack panel" style="max-width:620px"><label>Shop name<input name="shopName" value="${shop?.shopName ?? ""}" required maxlength="100"></label>
      <label>Contact details<input name="contactDetail" value="${shop?.contactDetail ?? ""}" required maxlength="200"></label>
      <label>Pickup address<input name="pickupAddress" value="${shop?.pickupAddress ?? ""}" maxlength="300"></label><p class="error" role="alert"></p>
      <div><button class="primary">${shop ? "Send again" : "Send application"}</button></div></form>`
      : html`<dl class="facts" style="max-width:620px"><div><dt>Contact</dt><dd>${shop.contactDetail}</dd></div><div><dt>Pickup address</dt><dd>${shop.pickupAddress}</dd></div></dl>
        ${shop.canSell && html`<p style="margin-top:24px"><a class="button primary" href="#/seller/listings/new">Add a listing</a></p>`}`}`);
  if (editable) onSubmit($("#main form"), async (values) => { await post("/api/seller/shop", values); toast("Your application was sent."); reload(); });
}

export async function listings({ alive, reload }) {
  const { products } = await get("/api/seller/products");
  if (!alive()) return;
  show(html`<div class="row between"><h1>Listings</h1><a class="button primary" href="#/seller/listings/new">Add a listing</a></div>
    <p class="lead">Changes go to an administrator. The published version stays on sale until the new one is approved.</p>
    ${products.length ? html`<div class="table"><table><thead><tr><th>Product</th><th>Kind</th><th>On sale</th><th>Latest revision</th><th>Administrator note</th><th></th></tr></thead><tbody>${products.map((p) => {
      const r = p.revisions[0];
      return html`<tr><td><div class="row"><img class="mini" src="${photo(r?.images[0])}" alt=""><div><strong>${p.name}</strong><div class="small muted">${p.variants.map((v) => v.sku).join(", ")}</div></div></div></td><td>${p.kind}</td><td>${p.published ? "Yes" : "No"}</td>
        <td>Version ${r?.version} ${r && tag(r.status)}</td><td>${r?.reviewReasons}</td><td><div class="row">${r?.status === "Submitted" ? html`<span class="muted small">In review</span>` : html`<a class="button" href="#/seller/listings/${p.productId}">Edit</a>`}
        ${r?.status === "Draft" && html`<button class="primary" data-submit="${r.revisionId}">Send for review</button>`}</div></td></tr>`;
    })}</tbody></table></div>` : empty("No listings yet", "Add your first product and send it for review.")}`);
  $$("[data-submit]").forEach((b) => b.onclick = () => busy(b, async () => { await post(`/api/seller/revisions/${b.dataset.submit}/submit`); toast("The listing was sent for review."); reload(); }));
}

export async function editor({ params: [id], alive }) {
  const product = id === "new" ? null : (await get("/api/seller/products")).products.find((p) => p.productId === +id);
  if (!alive()) return;
  if (id !== "new" && !product) throw new Error("This listing does not exist in your shop.");
  const last = product?.revisions[0], draft = last?.status === "Draft" ? last : null;
  let kind = product?.kind ?? "Plant";
  const facts = { ...(last?.facts ?? {}) };
  const images = [...(last?.images ?? [])];
  let variants = last?.variants.length ? last.variants.map((v) => ({ ...v, variantId: v.variantId ?? product.variants.find((p) => p.sku === v.sku)?.variantId ?? null }))
    : [{ sku: "", optionValues: {}, price: "", saleStatus: "Active" }];

  const draw = () => {
    const { kinds, categories } = state.catalogue;
    show(html`<p><a href="#/seller/listings">All listings</a></p><h1>${product ? `Edit ${product.name}` : "New listing"}</h1>
      ${last?.reviewReasons && html`<p class="notice"><strong>Administrator note:</strong> ${last.reviewReasons}</p>`}
      <form class="stack" style="max-width:860px"><section class="panel stack"><h2>Product</h2>
        ${!product && html`<label>Product kind<select name="kind">${Object.keys(kinds).map((k) => html`<option ${k === kind ? "selected" : ""}>${k}</option>`)}</select></label>`}
        <label>Name<input name="name" value="${facts.name ?? ""}" maxlength="150"></label><label>Description<textarea name="description" maxlength="2000">${facts.description ?? ""}</textarea></label>
        <label>Category<select name="categoryId">${categories.filter((c) => c.slug.startsWith(kind.toLowerCase())).map((c) => html`<option value="${c.categoryId}" ${c.categoryId === +facts.categoryId ? "selected" : ""}>${c.name}</option>`)}</select></label></section>
      <section class="panel"><h2>${kind} details</h2><div class="two">${Object.entries(kinds[kind]).map(([name, f]) => html`<label>${f.label}${!f.required && " (optional)"}${f.type === "bool"
        ? html`<select name="${name}"><option value="">Not stated</option><option value="true" ${facts[name] === true || facts[name] === "true" ? "selected" : ""}>Yes</option><option value="false" ${facts[name] === false || facts[name] === "false" ? "selected" : ""}>No</option></select>`
        : html`<input name="${name}" value="${facts[name] ?? ""}" ${f.type === "str" ? "" : html`type="number" min="0" step="${f.type === "int" ? 1 : "any"}"`}>`}</label>`)}</div></section>
      <section class="panel stack"><h2>Options and prices</h2>${variants.map((v, i) => html`<div class="variant" data-variant="${i}"><label>SKU<input data-field="sku" value="${v.sku}" maxlength="60"></label>
        <label>Option, for example Size: Small<input data-field="options" value="${v.optionText ?? options(v.optionValues)}" maxlength="200"></label><label>Price (VND)<input data-field="price" type="number" min="0" value="${v.price}"></label>
        <label>Sale<select data-field="saleStatus"><option>Active</option><option ${v.saleStatus === "Inactive" ? "selected" : ""}>Inactive</option></select></label>
        ${v.variantId || variants.length === 1 ? html`<span></span>` : html`<button type="button" class="danger" data-drop="${i}" aria-label="Remove option ${i + 1}">×</button>`}</div>`)}
        <div><button type="button" id="more">Add an option</button></div></section>
      <section class="panel stack"><h2>Photos</h2><div class="photos">${images.map((n, i) => html`<figure><img src="${photo(n)}" alt="Photo ${i + 1}"><button type="button" data-unpick="${i}" aria-label="Remove photo ${i + 1}">×</button></figure>`)}</div>
        ${images.length < 6 && html`<label>Add a photo<input type="file" id="add-photo" accept="image/jpeg,image/png,image/webp"></label>`}</section>
      <p class="error" role="alert"></p><div class="row"><button class="primary" value="submit">Save and send for review</button><button value="draft">Save draft</button></div></form>`);
    const form = $("#main form");
    const keep = () => {
      for (const [k, v] of new FormData(form)) if (k !== "kind") facts[k] = v;
      variants = variants.map((v, i) => { const read = (f) => $(`[data-variant="${i}"] [data-field=${f}]`).value; return { ...v, sku: read("sku"), optionText: read("options"), price: read("price"), saleStatus: read("saleStatus") }; });
    };
    const redraw = (change) => { keep(); change(); const y = scrollY; draw(); scrollTo(0, y); };
    if (form.kind) form.kind.onchange = () => redraw(() => { kind = form.kind.value; delete facts.categoryId; });
    $("#more").onclick = () => redraw(() => variants.push({ sku: "", optionValues: {}, price: "", saleStatus: "Active" }));
    $$("[data-drop]").forEach((b) => b.onclick = () => redraw(() => variants.splice(+b.dataset.drop, 1)));
    $$("[data-unpick]").forEach((b) => b.onclick = () => redraw(() => images.splice(+b.dataset.unpick, 1)));
    if ($("#add-photo")) $("#add-photo").onchange = (e) => busy(e.target, async () => { const { image } = await post("/api/seller/photos", e.target.files[0]); redraw(() => images.push(image)); }, $(".error", form));
    let saved = { revisionId: draft?.revisionId ?? null, productId: product?.productId ?? null };
    onSubmit(form, async (_, button) => {
      keep();
      const own = Object.fromEntries(["name", "description", ...Object.keys(kinds[kind])].map((k) => [k, facts[k]]));
      const revision = await post("/api/seller/revisions", { ...saved, kind, images, facts: { ...own, categoryId: +facts.categoryId },
        variants: variants.map((v) => ({ variantId: v.variantId ?? null, sku: v.sku, price: v.price, saleStatus: v.saleStatus, optionValues: parseOptions(v.optionText) })) });
      saved = { revisionId: revision.revisionId, productId: revision.productId };
      if (button.value === "submit") await post(`/api/seller/revisions/${revision.revisionId}/submit`);
      toast(button.value === "submit" ? "The listing was sent for review." : "The draft is saved.");
      location.hash = "#/seller/listings";
    });
  };
  draw();
}

// "Size: Small, 14 cm pot" keeps a comma inside a value, because only "name:" starts a new option.
function parseOptions(text) {
  const values = {};
  for (const part of text.split(/,\s*(?=[^,:]+:)/)) {
    const [name, ...rest] = part.split(":");
    if (rest.length) values[name.trim()] = rest.join(":").trim(); else if (name.trim()) values.Option = name.trim();
  }
  return values;
}

export async function stock({ query, alive, reload }) {
  const below = query.get("below") ?? "";
  const { stock: rows } = await get(`/api/seller/stock?below=${encodeURIComponent(below)}`);
  if (!alive()) return;
  show(html`<h1>Stock</h1><p class="lead">Held units belong to unfinished checkouts and committed units to paid orders. Customers can buy only the available units.</p>
    <form class="row" style="margin-bottom:20px;align-items:end"><label>Show options with fewer available units than<input name="below" type="number" min="0" value="${below}" style="width:140px"></label><button>Apply</button>${below && html`<a href="#/seller/stock">Show all</a>`}</form>
    ${rows.length ? html`<div class="table"><table><thead><tr><th>Product</th><th>SKU</th><th class="right">In shop</th><th class="right">Held</th><th class="right">Committed</th><th class="right">Available</th><th>Updated</th><th></th></tr></thead><tbody>
    ${rows.map((s) => html`<tr><td><strong>${s.name}</strong><div class="small muted">${options(s.options)}</div></td><td>${s.sku}</td><td class="right num">${s.saleable}</td><td class="right num">${s.held}</td><td class="right num">${s.committed}</td>
      <td class="right num"><strong>${s.available}</strong></td><td class="small">${when(s.updatedAt)}</td><td><div class="row"><button data-edit="${s.variantId}">Update</button><button class="link" data-history="${s.variantId}">History</button></div></td></tr>`)}</tbody></table></div>`
      : empty("Nothing to show", below ? "No option is below this quantity." : "Stock appears after your first listing is approved.")}`);
  onSubmit($("#main form"), async (v) => { location.hash = v.below ? `#/seller/stock?below=${v.below}` : "#/seller/stock"; });
  $$("[data-edit]").forEach((b) => b.onclick = () => {
    const s = rows.find((r) => r.variantId === +b.dataset.edit);
    askFor({ title: `Stock of ${s.name}`, text: `${s.sku}. Count all units in the shop, including ${s.held + s.committed} already held or sold.`, action: "Update stock",
      fields: [{ name: "saleable", label: "Units in the shop", type: "number", value: s.saleable, required: true }, { name: "reason", label: "Reason", required: true }] },
    async (v) => { await api("PUT", `/api/seller/stock/${s.variantId}`, { saleable: +v.saleable, reason: v.reason }); toast("Stock updated."); reload(); });
  });
  $$("[data-history]").forEach((b) => b.onclick = () => busy(b, async () => {
    const { movements } = await get(`/api/seller/stock/${b.dataset.history}/movements`), dialog = $("#dialog");
    dialog.innerHTML = String(html`<h2>Stock updates</h2>${movements.length ? history(movements) : html`<p>No updates yet.</p>`}<button>Close</button>`);
    $("button", dialog).onclick = () => dialog.close();
    dialog.showModal();
  }));
}

export async function orders({ alive, reload }) {
  const { orders: list } = await get("/api/seller/orders");
  if (!alive()) return;
  show(html`<h1>Shop orders</h1><p class="lead">Every order here has a verified payment.</p>${list.length ? list.map((o) => html`<section class="panel"><div class="row between"><h2>${o.orderCode}</h2>${tag(o.status)}</div>
    <p>${o.items.map((i) => html`${i.quantity} × ${i.name} <span class="muted small">(${i.sku})</span><br>`)}</p><p class="small muted">${when(o.createdAt)}. Deliver to ${o.receiverName}, ${o.receiverPhone}, ${o.address}</p>
    <div class="row between"><span class="total">${money(o.total)}</span>${o.status === "Confirmed" ? html`<button class="primary" data-do="process" data-id="${o.orderId}">Start processing</button>`
      : o.status === "Processing" ? html`<button class="primary" data-do="complete" data-id="${o.orderId}">Mark as completed</button>` : ""}</div></section>`)
    : empty("No orders yet", "Paid orders for your shop appear here.")}`);
  $$("[data-do]").forEach((b) => b.onclick = () => busy(b, async () => { await post(`/api/seller/orders/${b.dataset.id}/${b.dataset.do}`); toast("The order was updated."); reload(); }));
}

export async function cases({ alive, reload }) {
  const { cases: list } = await get("/api/seller/cases");
  if (!alive()) return;
  show(html`<h1>Purchase cases</h1><p class="lead">Reply with the facts you know. Support staff make the decision.</p>${list.length ? list.map((c) => html`<section class="panel"><div class="row between"><h2>Case ${c.caseId}, order ${c.order.orderCode}</h2>${tag(c.status)}</div>${caseBody(c)}
    ${["Open", "CancellationRequested"].includes(c.status) && html`<button data-reply="${c.caseId}" style="margin-top:12px">${c.sellerResponse ? "Change reply" : "Reply"}</button>`}</section>`) : empty("No cases", "Customer questions about your orders appear here.")}`);
  $$("[data-reply]").forEach((b) => b.onclick = () => askFor({ title: "Reply to the case", action: "Send reply", fields: [{ name: "response", label: "Reply", type: "textarea", required: true, value: list.find((c) => c.caseId === +b.dataset.reply).sellerResponse ?? "" }] },
    async (v) => { await post(`/api/seller/cases/${b.dataset.reply}/response`, v); toast("Your reply was sent."); reload(); }));
}

export const report = (context) => reportPage(context, "/api/seller/report", "Shop report", false);
