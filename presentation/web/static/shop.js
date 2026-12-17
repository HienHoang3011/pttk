// Customer pages: search, product, cart, checkout and orders.
import { $, $$, api, askFor, busy, caseBody, empty, get, history, html, icon, money, onSubmit, options, photo, post, show, stars, state, store, tag, toast, when } from "./core.js";

const KINDS = { Plant: "Plants", Book: "Books", Electronics: "Electronics", Furniture: "Furniture" };
// Filters that help a choice most. A min or max prefix limits a number.
const FILTERS = {
  Plant: [["lighRequirement", "Light"], ["careLevel", "Care level"], ["maxExpectedHeight", "Height up to (cm)"]],
  Book: [["author", "Author"], ["language", "Language"], ["edition", "Edition"]],
  Electronics: [["brand", "Brand"], ["compatibility", "Works with"], ["minWarrantyMonths", "Warranty from (months)"]],
  Furniture: [["material", "Material"], ["maxWidthCm", "Width up to (cm)"], ["maxDepthCm", "Depth up to (cm)"], ["assemblyRequired", "Assembly"]],
};
const QUESTIONS = {
  Plant: ["How often should I water it?", "Does it suit a dark bedroom?", "Is it safe for cats?"],
  Book: ["Which edition is this?", "How many pages does it have?"],
  Electronics: ["Is it compatible with my laptop?", "How long is the warranty?"],
  Furniture: ["Which tools do I need to assemble it?", "How wide is it?"],
};

// Search bar

const note = (text) => { $("#search-note").hidden = !text; $("#search-note").textContent = text; };

export function searchBar() {
  onSubmit($("#search"), async ({ q }) => {
    note("");
    const query = new URLSearchParams(location.hash.startsWith("#/?") ? location.hash.slice(3) : "");
    query.delete("image");
    if (q.trim()) query.set("q", q.trim()); else query.delete("q");
    go(query);
  });
  $("#photo").onclick = () => $("#photo-file").click();
  $("#photo-file").onchange = (event) => {
    const file = event.target.files[0];
    event.target.value = "";
    if (!file) return;
    if (state.imageQuery) URL.revokeObjectURL(state.imageQuery.url);
    state.imageQuery = { file, url: URL.createObjectURL(file) };
    note(""); $("#q").value = "";
    go(new URLSearchParams({ image: Date.now() }));
  };
  let recorder;
  $("#voice").onclick = async () => {
    if (recorder) return recorder.stop();
    let stream;
    try { stream = await navigator.mediaDevices.getUserMedia({ audio: true }); }
    catch { return note("The microphone is not available. Type your search instead."); }
    const button = $("#voice"), chunks = [];
    recorder = new MediaRecorder(stream);
    recorder.ondataavailable = (event) => chunks.push(event.data);
    recorder.onstop = async () => {
      const type = recorder.mimeType;
      recorder = null;
      stream.getTracks().forEach((t) => t.stop());
      button.classList.remove("live"); button.setAttribute("aria-label", "Search by voice");
      note("Turning your recording into text…");
      try {
        const { transcript } = await post("/api/search/voice", new Blob(chunks, { type }));
        $("#q").value = transcript; $("#q").focus();
        note("Check the text and correct it if needed, then press Search.");
      } catch (error) { note(error.message); }
    };
    recorder.start();
    button.classList.add("live"); button.setAttribute("aria-label", "Stop recording");
    note("Listening. Press the microphone again when you finish.");
    const own = recorder;
    setTimeout(() => own.state === "recording" && own.stop(), 20000);
  };
}

function go(query) {
  const target = `#/${query.size ? `?${query}` : ""}`;
  if (location.hash === target) dispatchEvent(new HashChangeEvent("hashchange")); else location.hash = target;
}

const SORTS = { "": "Best match", cheap: "Lowest price", dear: "Highest price", rated: "Best rated", stock: "Most available" };
const ORDER = { cheap: (a, b) => a.fromPrice - b.fromPrice, dear: (a, b) => b.fromPrice - a.fromPrice, rated: (a, b) => (b.rating ?? 0) - (a.rating ?? 0), stock: (a, b) => b.available - a.available };

export function placeholder() {
  show(html`<div role="status"><span class="skeleton" style="height:44px;width:320px;margin-bottom:28px"></span><ul class="grid" aria-hidden="true">${Array.from({ length: 8 }, () => html`<li><span class="skeleton" style="aspect-ratio:1"></span></li>`)}</ul><span class="small muted">Loading products…</span></div>`);
}

export async function browse({ query, alive }) {
  if (![...query.keys()].length) return home(alive);
  const kind = query.get("kind"), image = query.has("image") ? state.imageQuery : null, sort = query.get("sort") ?? "";
  $("#q").value = query.get("q") ?? "";
  const parameters = new URLSearchParams(query);
  ["image", "sort", "all"].forEach((k) => parameters.delete(k));
  await knowShops();
  let result;
  try { result = image ? await api("POST", `/api/search/image?${parameters}`, image.file) : await get(`/api/search?${parameters}`); }
  catch (error) { if (!alive()) return; result = { products: [], status: "Failed", message: error.message }; }
  if (!alive()) return;
  const products = ORDER[sort] ? [...result.products].sort(ORDER[sort]) : result.products;

  const categories = state.catalogue.categories.filter((c) => !kind || c.slug.startsWith(kind.toLowerCase()));
  const text = query.get("q"), selected = (a, b) => String(a) === b ? "selected" : "", value = (name) => query.get(name) ?? "";
  const field = ([name, title]) => name === "assemblyRequired"
    ? html`<label>${title}<select name="f.${name}"><option value="">Any</option><option value="no" ${selected("no", value("f." + name))}>No assembly</option>
        <option value="yes" ${selected("yes", value("f." + name))}>Needs assembly</option></select></label>`
    : html`<label>${title}<input name="f.${name}" value="${value("f." + name)}" ${/^(min|max)/.test(name) ? html`type="number" min="0"` : ""}></label>`;
  const saved = store.read("filters", []);
  show(html`<h1>${image ? "Products similar to your photo" : text ? html`Results for “${text}”` : kind ? KINDS[kind] : "Everything for sale now"}</h1>
    <div class="kinds" role="group" aria-label="Product kind"><button data-kind="" aria-pressed="${!kind}">All</button>
      ${Object.entries(KINDS).map(([k, name]) => html`<button data-kind="${k}" aria-pressed="${k === kind}">${name}</button>`)}</div>
    <div class="browse"><aside class="filters"><details ${innerWidth > 900 ? "open" : ""}><summary>Filters</summary><form>
      <label>Category<select name="categoryId"><option value="">All categories</option>${categories.map((c) => html`<option value="${c.categoryId}" ${selected(c.categoryId, query.get("categoryId"))}>${c.name}</option>`)}</select></label>
      <label>Shop<select name="shopId"><option value="">All shops</option>${state.shops.map((s) => html`<option value="${s.shopId}" ${selected(s.shopId, query.get("shopId"))}>${s.shopName}</option>`)}</select></label>
      <fieldset><legend>Price in VND</legend><div class="pair"><input name="minPrice" type="number" min="0" step="1000" placeholder="From" aria-label="Lowest price" value="${value("minPrice")}"><input name="maxPrice" type="number" min="0" step="1000" placeholder="To" aria-label="Highest price" value="${value("maxPrice")}"></div></fieldset>
      ${(FILTERS[kind] ?? []).map(field)}
      <p class="error" role="alert"></p><button class="primary">Apply filters</button></form>
      ${state.account?.customer && html`<section class="saved"><h3>Saved filters</h3>${saved.length ? html`<ul>${saved.map((s, i) => html`<li><a href="#/?${s.query}">${s.name}</a><button data-forget="${i}" aria-label="Delete ${s.name}">${icon("close")}</button></li>`)}</ul>` : html`<p class="small muted">Keep a set of filters for next time.</p>`}
        <button id="save-filter">Save these filters</button></section>`}</details></aside>
    <section aria-label="Results"><div class="bar"><div class="chips"><span class="muted" style="align-self:center">${products.length} ${products.length === 1 ? "offer" : "offers"}</span>${applied(query).map(([k, name]) => html`<button data-drop="${k}" aria-label="Remove filter ${name}">${name} ×</button>`)}</div>
        <label>Sort by<select id="sort">${Object.entries(SORTS).map(([k, name]) => html`<option value="${k}" ${selected(k, sort)}>${name}</option>`)}</select></label></div>
      ${image && html`<div class="notice row"><img class="preview" src="${image.url}" alt="Your photo"><span>These offers look similar. Check the details before you buy, because a photo does not identify a product.</span></div>`}
      ${result.keywordFallback && html`<div class="notice warm">Matching by meaning is not available now. These results use your exact words.</div>`}
      ${products.length ? html`<ul class="grid">${products.map(card)}</ul>` : noMatch(result)}</section></div>`);

  const change = (edit) => { const next = new URLSearchParams(query); edit(next); if (![...next.keys()].length) next.set("all", "1"); go(next); };
  $$("[data-kind]").forEach((b) => b.onclick = () => change((next) => {
    [...next.keys()].filter((k) => k.startsWith("f.") || k === "categoryId").forEach((k) => next.delete(k));
    if (b.dataset.kind) next.set("kind", b.dataset.kind); else next.delete("kind");
  }));
  onSubmit($(".filters form"), async (values) => {
    if (values.minPrice && values.maxPrice && +values.minPrice > +values.maxPrice) throw new Error("The lowest price is above the highest price.");
    change((next) => Object.entries(values).forEach(([k, v]) => v.trim() ? next.set(k, v.trim()) : next.delete(k)));
  });
  $$("[data-drop]").forEach((b) => b.onclick = () => change((next) => next.delete(b.dataset.drop)));
  $("#sort").onchange = (e) => change((next) => e.target.value ? next.set("sort", e.target.value) : next.delete("sort"));
  if ($("#save-filter")) $("#save-filter").onclick = () => {
    const keep = new URLSearchParams(query);
    ["image", "all"].forEach((k) => keep.delete(k));
    if (!keep.size) return toast("Choose a product kind or a filter first.");
    askFor({ title: "Save these filters", action: "Save", fields: [{ name: "name", label: "Name", value: [text, ...applied(query).map(([, n]) => n)].filter(Boolean).join(", ") || KINDS[kind] || "My filters", required: true }] },
      async ({ name }) => { store.write("filters", [...saved, { name: name.slice(0, 60), query: String(keep) }].slice(-12)); toast("The filters are saved in this browser."); go(query); });
  };
  $$("[data-forget]").forEach((b) => b.onclick = () => { store.write("filters", saved.filter((_, i) => i !== +b.dataset.forget)); go(query); });
  if ($("#retry")) $("#retry").onclick = () => go(query);
}

/** The filters in use, with names a customer understands. */
function applied(query) {
  const names = Object.fromEntries(Object.values(FILTERS).flat().map(([k, title]) => ["f." + k, title]));
  return [...query].filter(([k]) => k.startsWith("f.") || ["categoryId", "shopId", "minPrice", "maxPrice"].includes(k)).map(([k, v]) => [k,
    k === "categoryId" ? state.catalogue.categories.find((c) => String(c.categoryId) === v)?.name ?? v : k === "shopId" ? state.shops.find((s) => String(s.shopId) === v)?.shopName ?? v
      : k === "minPrice" ? `From ${money(+v)}` : k === "maxPrice" ? `Up to ${money(+v)}` : `${names[k] ?? k}: ${v}`]);
}

async function knowShops() {
  if (state.shops) return;
  const { products } = await get("/api/search");
  state.shops = [...new Map(products.map((p) => [p.shopId, { shopId: p.shopId, shopName: p.shopName, image: p.image }])).values()];
}

async function home(alive) {
  $("#q").value = "";
  const { products, status } = await get("/api/search");
  if (!alive()) return;
  if (!products.length) return show(noMatch({ status }));
  state.shops = [...new Map(products.map((p) => [p.shopId, { shopId: p.shopId, shopName: p.shopName, image: p.image }])).values()];
  const of = (kind) => products.filter((p) => p.kind === kind);
  const mixed = [0, 4, 8].flatMap((n) => ["Plant", "Electronics", "Furniture", "Book"].map((k) => of(k)[n])).filter(Boolean).slice(0, 9);
  const top = (list) => [...list].sort((a, b) => (b.rating ?? 0) * b.reviewCount - (a.rating ?? 0) * a.reviewCount).slice(0, 5);
  show(html`<section class="hero"><div><h1>Plants, books, tech and furniture from local shops</h1><p>Describe what you need in your own words, say it aloud or show a photo.</p>
      <div class="row"><button class="accent" data-open="#photo">${icon("photo")}Search by photo</button><button data-open="#voice">${icon("mic")}Search by voice</button></div></div>
      <div class="collage">${mixed.map((p) => html`<a href="#/product/${p.productId}" aria-label="${p.name}"><img src="${photo(p.image)}" alt=""></a>`)}</div></section>
    <nav class="tiles" aria-label="Product kinds">${Object.entries(KINDS).map(([k, name]) => html`<a class="tile ${k}" href="#/?kind=${k}"><span><strong>${name}</strong>${of(k).length} offers</span><img src="${photo(of(k)[1]?.image)}" alt=""></a>`)}</nav>
    ${Object.entries(KINDS).map(([k, name]) => html`<section class="shelf"><div class="row between"><h2>${name}</h2><a href="#/?kind=${k}">See all ${name.toLowerCase()}</a></div><ul class="grid">${top(of(k)).map(card)}</ul></section>`)}
    <section class="shelf"><h2 style="margin-bottom:18px">Shops on Northfield</h2><div class="shops">${state.shops.map((s) => html`<a href="#/?shopId=${s.shopId}"><img src="${photo(s.image)}" alt=""><span><strong>${s.shopName}</strong><br><span class="small muted">${products.filter((p) => p.shopId === s.shopId).length} offers</span></span></a>`)}</div></section>`);
  $$("[data-open]").forEach((b) => b.onclick = () => $(b.dataset.open).click());
}

const score = (p) => p.reviewCount ? html`<span class="star" aria-label="${p.rating} out of 5 from ${p.reviewCount} reviews">★ ${p.rating} (${p.reviewCount})</span>` : "";
const card = (p) => html`<li class="card"><figure><img src="${photo(p.image)}" alt="" loading="lazy" width="400" height="400">${p.available <= 3 && html`<span class="tag">Only ${p.available} left</span>`}</figure><h3><a href="#/product/${p.productId}">${p.name}</a></h3>
  <p class="price">${p.priceVaries && "From "}${money(p.fromPrice)}</p><p class="small muted">${p.shopName} ${score(p)}</p><p class="small muted">${p.fact}</p></li>`;

const noMatch = ({ status, message }) => status === "Unavailable" || status === "Failed"
  ? empty(message ?? "The catalogue is not available now", "You can try again, type a search or browse a product kind.", html`<button id="retry" class="primary">Try again</button>`)
  : status === "NoExactMatch" ? empty("No product has this code", "Check the ISBN or model number, or describe the product in a few words.")
  : empty("No matching offers", "Try other words, remove a filter or browse a product kind.", html`<a class="button" href="#/?all=1">Browse everything</a>`);

// Product

export async function product({ params: [id], alive }) {
  const p = await get(`/api/products/${id}`);
  if (!alive()) return;
  const first = p.variants.find((v) => v.available) ?? p.variants[0];
  const similar = (await get(`/api/search?kind=${p.kind}`)).products.filter((o) => o.productId !== p.productId);
  const isbn = (o) => o.name === p.name && o.shopId !== p.shopId;
  similar.sort((a, b) => isbn(b) - isbn(a) || (b.category === p.category) - (a.category === p.category));
  const { guides } = await get(`/api/products/${id}/guides`);
  if (!alive()) return;
  show(html`<nav class="crumbs" aria-label="Breadcrumb"><a href="#/">Home</a> / <a href="#/?kind=${p.kind}">${KINDS[p.kind]}</a> / <span>${p.category}</span></nav><div class="product"><div><img id="picture" src="${photo(p.image)}" alt="${p.name}">
      ${p.images.length > 1 && html`<div class="thumbs">${p.images.map((i, n) => html`<button data-image="${i}" aria-label="Photo ${n + 1}"><img src="${photo(i)}" alt=""></button>`)}</div>`}</div>
    <div><h1>${p.name}</h1><p>Sold by <a href="#/?shopId=${p.shopId}">${p.shopName}</a> ${score(p)}</p><p class="bigprice" aria-live="polite">${money(first?.price)}</p>
      <p>${p.description}</p><form id="buy"><fieldset class="options"><legend>Options</legend>
      ${p.variants.map((v) => html`<label class="option"><input type="radio" name="variantId" value="${v.variantId}" ${v === first ? "checked" : ""} ${v.available ? "" : "disabled"}>
        <span>${options(v.options) || v.sku}<br><span class="small muted">${v.available ? `${v.available} available` : "Out of stock"}</span></span><span class="price">${money(v.price)}</span></label>`)}</fieldset>
      <div class="buy"><label>Quantity<input name="quantity" type="number" min="1" max="${first?.available || 1}" value="1" required></label>
      <button class="primary" ${first?.available ? "" : "disabled"}>${icon("cart")}Add to cart</button></div>
      <p class="small muted" style="margin-top:10px">Stock is held for you only when you start the checkout.</p><p class="error" role="alert"></p></form>
      ${state.account?.role === "Administrator" && html`<button class="danger" id="suspend">Suspend this listing</button>`}</div></div>
    <div class="below"><div><section><h2>Details</h2><dl class="facts">${p.specifications.map(([k, v]) => html`<div><dt>${k}</dt><dd>${v}</dd></div>`)}</dl>
</section>
      ${guides.length > 0 && html`<section><h2>Guides</h2>${guides.map((g) => html`<details class="guide"><summary>${g.title} <span class="small muted">revision ${g.revision}</span></summary>${g.passages.map((x) => html`<p>${x}</p>`)}</details>`)}</section>`}
      <section><h2>Reviews from buyers</h2>${p.reviews.length ? p.reviews.map((r) => html`<div class="review">${stars(r.rating)} <span class="small muted">${when(r.createdAt)}</span><div>${r.comment}</div></div>`)
        : html`<p class="muted">No reviews yet. Only customers with a completed order can review.</p>`}</section></div>
    <section class="chat" aria-label="Product assistant"><h2>Ask about this product</h2><p class="small muted">Answers use the approved listing and guides only. They cannot see your orders.</p>
      <div class="talk" aria-live="polite"></div><div class="suggest">${QUESTIONS[p.kind].map((q) => html`<button>${q}</button>`)}</div>
      <form><input name="question" maxlength="500" required aria-label="Your question" placeholder="Type a question"><button class="primary">Ask</button></form></section></div>
    ${similar.length > 0 && html`<section class="shelf"><h2 style="margin-bottom:18px">${isbn(similar[0]) ? "Also sold by other shops, and similar products" : "Similar products"}</h2><ul class="grid">${similar.slice(0, 5).map(card)}</ul></section>`}`);
  $$("[name=variantId]").forEach((r) => r.onchange = () => {
    const v = p.variants.find((x) => x.variantId === +r.value);
    $(".bigprice").textContent = money(v.price); $("#buy [name=quantity]").max = v.available;
  });

  $$("[data-image]").forEach((b) => b.onclick = () => { $("#picture").src = photo(b.dataset.image); });
  onSubmit($("#buy"), async ({ variantId, quantity }) => {
    if (!state.account) { sessionStorage.setItem("after", location.hash); location.hash = "#/sign-in"; return; }
    changed(await post("/api/cart", { variantId: +variantId, quantity: +quantity }));
    toast(`${p.name} is in your cart.`);
  });
  const ask = async (question) => {
    const talk = $(".talk");
    talk.insertAdjacentHTML("beforeend", String(html`<div class="ask">${question}</div><div class="reply muted">Reading the approved information…</div>`));
    const reply = talk.lastElementChild;
    talk.scrollTop = talk.scrollHeight;
    try {
      const a = await post(`/api/products/${id}/questions`, { question, variantId: +$("[name=variantId]:checked")?.value || null });
      reply.classList.remove("muted");
      reply.innerHTML = String(html`${a.status === "PassagesOnly" && html`<p class="small muted">A written answer is not available now. These approved passages may help:</p>`}
        <p class="pre">${a.text}</p>${a.sources.length ? html`<ul class="small muted" aria-label="Sources">${a.sources.map((s) => html`<li>${s}</li>`)}</ul>` : ""}`);
    } catch (error) { reply.textContent = `${error.message} You can read the full guides on this page.`; }
    talk.scrollTop = talk.scrollHeight;
  };
  $$(".suggest button").forEach((b) => b.onclick = () => busy(b, () => ask(b.textContent)));
  onSubmit($(".chat form"), async ({ question }) => { $(".chat input").value = ""; await ask(question); });
  if ($("#suspend")) $("#suspend").onclick = () => askFor({ title: `Suspend ${p.name}?`, text: "New purchases stop now. Confirmed orders stay unchanged.",
    fields: [{ name: "reason", label: "Reason", type: "textarea", required: true }], action: "Suspend listing", danger: true },
  async (values) => { await post(`/api/staff/products/${id}/suspend`, values); toast("The listing is suspended."); location.hash = "#/"; });
}

// Cart and checkout

const changed = (cart) => { dispatchEvent(new CustomEvent("cart", { detail: cart.count })); return cart; };

export async function cart({ alive }) {
  const data = changed(await get("/api/cart"));
  if (alive()) drawCart(data);
}

function drawCart(data) {
  // Remember the price shown last time, so a change is pointed out on its line (UC03, A2).
  const seen = store.read("prices", {}), now = {};
  data.groups.flatMap((g) => g.items).forEach((i) => { now[i.variantId] = i.price; i.before = seen[i.variantId] ?? i.price; });
  store.write("prices", now);
  if (!data.groups.length) return show(html`<h1>Your cart</h1>${empty("Your cart is empty", "Products you add appear here, grouped by shop.", html`<a class="button primary" href="#/">Browse products</a>`)}`);
  show(html`<h1>Your cart</h1><p class="lead">Each shop group is a separate order with its own payment.</p>
    ${data.groups.map((g) => html`<section class="panel"><h2 class="row">${icon("shop")}${g.shopName}</h2>${g.items.map((i) => html`<div class="line">
      <img src="${photo(i.image)}" alt=""><div><a href="#/product/${i.productId}"><strong>${i.name}</strong></a><p class="small muted">${options(i.options)}</p>
        <p class="small num">${money(i.price)} each</p>${i.before !== i.price && html`<p class="changed">The price changed from ${money(i.before)}</p>`}${i.problem && html`<p class="problem">${i.problem}</p>`}</div>
      <div><input type="number" min="1" value="${i.quantity}" data-quantity="${i.variantId}" aria-label="Quantity of ${i.name}"><button class="link small" data-remove="${i.variantId}">Remove</button></div>
      <div class="price right">${money(i.amount)}</div></div>`)}
      <div class="row between" style="padding-top:16px;border-top:1px solid var(--line)"><span>Subtotal <span class="total">${money(g.subtotal)}</span></span>
      ${g.items.some((i) => i.problem) ? html`<span class="problem">Fix the marked items before checkout</span>` : html`<a class="button primary" href="#/buy/${g.shopId}">Check out this shop</a>`}</div></section>`)}`);
  const update = (control, call) => busy(control, async () => {
    try { drawCart(changed(await call())); } catch (error) { toast(error.message); drawCart(changed(await get("/api/cart"))); }
  });
  $$("[data-quantity]").forEach((i) => i.onchange = () => update(i, () => api("PUT", `/api/cart/${i.dataset.quantity}`, { quantity: +i.value })));
  $$("[data-remove]").forEach((b) => b.onclick = () => update(b, () => api("DELETE", `/api/cart/${b.dataset.remove}`)));
}

export async function delivery({ params: [shopId], alive }) {
  const data = await get("/api/cart"), group = data.groups.find((g) => g.shopId === +shopId);
  if (!alive()) return;
  if (!group) return void (location.hash = "#/cart");
  const a = state.account;
  show(html`${steps(1)}<h1>Delivery details</h1><p class="lead">Order from ${group.shopName}</p><div class="split"><form class="stack">
    <label>Recipient name<input name="receiverName" autocomplete="name" value="${a.displayName}" required maxlength="100"></label>
    <label>Phone number<input name="receiverPhone" type="tel" autocomplete="tel" value="${a.phoneNumber}" required maxlength="20"></label>
    <label>Delivery address<textarea name="address" autocomplete="street-address" required maxlength="300"></textarea></label>
    <p class="error" role="alert"></p><div class="row"><button class="primary">Accept ${money(group.subtotal)} and hold the items</button><a href="#/cart">Back to cart</a></div></form>
    ${summary(group.items, group.subtotal)}</div>`);
  // The same details keep the same reference, so a repeated press cannot create a second hold.
  let last, reference;
  onSubmit($("#main form"), async (values) => {
    const body = { ...values, cartId: data.cartId, shopId: +shopId, expectedTotal: group.subtotal };
    if (JSON.stringify(body) !== last) { last = JSON.stringify(body); reference = crypto.randomUUID(); }
    const hold = await post("/api/checkouts", { ...body, requestReference: reference });
    location.replace(`#/checkout/${hold.checkoutRef}`);
  });
}

const steps = (n) => html`<ol class="steps">${["Delivery", "Payment", "Confirmed"].map((s, i) => html`<li class="${i < n ? "done" : ""}" ${i === n - 1 ? html`aria-current="step"` : ""}>${s}</li>`)}</ol>`;
const summary = (items, total) => html`<aside class="panel side"><h2>Order summary</h2>${items.map((i) => html`<div class="row between" style="padding:8px 0"><span>${i.quantity} × ${i.name}<br>
  <span class="small muted">${options(i.options)}</span></span><span class="num">${money(i.amount)}</span></div>`)}
  <div class="row between" style="border-top:1px solid var(--line);padding-top:12px;margin-top:8px"><span>Total</span><span class="total">${money(total)}</span></div></aside>`;

export async function checkout({ params: [reference], alive }) {
  const c = await get(`/api/checkouts/${reference}`);
  if (!alive()) return;
  const paid = c.payment?.status === "Approved", pending = c.payment?.status === "Pending";
  const body = {
    Confirmed: () => html`<h1>Your order is confirmed</h1><p class="lead">Order ${c.orderCode} from ${c.shopName} is paid. The shop can now prepare it.</p>
      <div class="row"><a class="button primary" href="#/orders/${c.orderCode}">View order</a><a class="button" href="#/">Continue shopping</a></div>`,
    Expired: () => html`<h1>The stock hold expired</h1><p class="lead">${paid ? `The provider approved payment ${c.payment.providerReference} after the hold ended. No order was created, and the payment is recorded for checking.`
      : "The items returned to the shop. Your cart still has them, so you can check out again."}</p><a class="button primary" href="#/cart">Back to cart</a>`,
    Released: () => html`<h1>The payment was declined</h1><p class="lead">No order was created and the stock hold ended. Your cart still has the items.</p><a class="button primary" href="#/cart">Back to cart</a>`,
    Active: () => html`<h1>Pay for your order</h1><p class="lead">The items are held for you. Pay before the time ends.</p>
      <p class="clock" role="timer" aria-label="Time left"></p><p class="small muted">minutes left. Checkout ${c.checkoutRef}</p>
      ${c.payment?.status.endsWith("Mismatch") && html`<p class="error">The provider reported a different amount, so payment ${c.payment.providerReference} was not used. Try again or contact support.</p>`}
      ${pending && html`<p class="notice">Payment ${c.payment.providerReference} has no final result yet. This page updates when it arrives.</p>`}
      <form class="stack" style="margin-top:18px"><fieldset class="methods"><legend>Payment method</legend>${["Card", "Bank transfer", "E-wallet"].map((m, i) => html`<label class="option"><input type="radio" name="method" value="${m}" ${i ? "" : "checked"}><span>${m}</span></label>`)}</fieldset>
      <p class="error" role="alert"></p><div><button class="primary">${pending ? "Start a new payment" : "Go to payment provider"}</button></div>
      <p class="small muted">You enter payment details on the provider's page. Northfield never stores them.</p></form>`,
  }[c.status]();
  show(html`${steps(c.status === "Confirmed" ? 3 : 2)}<div class="split"><section>${body}</section>${summary(c.items, c.total)}</div>`);
  get("/api/cart").then(changed).catch(() => {});
  if (c.status !== "Active") return;
  onSubmit($("#main form"), async (values) => { location.href = (await post(`/api/checkouts/${reference}/payments`, values)).redirectUrl; });
  const end = new Date(c.expiresAt);
  let ticks = 0;
  const tick = async () => {
    if (!alive()) return clearInterval(timer);
    const left = Math.max(0, Math.ceil((end - Date.now()) / 1000));
    $(".clock").textContent = `${Math.floor(left / 60)}:${String(left % 60).padStart(2, "0")}`;
    $(".clock").classList.toggle("late", left < 60);
    if (left === 0 || (pending && ++ticks % 4 === 0)) {
      const now = await get(`/api/checkouts/${reference}`).catch(() => null);
      if (now && now.status !== "Active" && alive()) { clearInterval(timer); dispatchEvent(new HashChangeEvent("hashchange")); }
    }
  };
  const timer = setInterval(tick, 1000);
  tick();
}

// Orders

export async function orders({ alive }) {
  const [{ orders: list }, { checkouts }] = await Promise.all([get("/api/orders"), get("/api/checkouts")]);
  if (!alive()) return;
  show(html`<h1 style="margin-bottom:20px">Your orders</h1>${checkouts.length > 0 && html`<section class="panel"><h2>Checkouts without an order</h2><div class="table"><table><thead><tr><th>Checkout</th><th>Started</th><th>Shop</th><th>Stock hold</th><th>Payment</th><th class="right">Total</th></tr></thead><tbody>
      ${checkouts.map((c) => html`<tr><td><a href="#/checkout/${c.checkoutRef}">${c.status === "Active" ? "Continue to payment" : "View result"}</a><div class="small muted">${c.items.map((i) => `${i.quantity} × ${i.name}`).join(", ")}</div></td><td>${when(c.createdAt)}</td><td>${c.shopName}</td><td>${tag(c.status)}</td>
        <td>${c.payment ? html`${tag(c.payment.status)}<div class="small muted">${c.payment.providerReference}</div>` : "Not started"}</td><td class="right num">${money(c.total)}</td></tr>`)}</tbody></table></div></section>`}${list.length ? html`<div class="table"><table><thead><tr><th>Order</th><th>Date</th><th>Shop</th><th>Items</th><th>Status</th><th class="right">Total</th></tr></thead>
    <tbody>${list.map((o) => html`<tr><td><a href="#/orders/${o.orderCode}">${o.orderCode}</a></td><td>${when(o.createdAt)}</td><td>${o.shopName}</td>
    <td>${o.items.map((i) => `${i.quantity} × ${i.name}`).join(", ")}</td><td>${tag(o.status)}</td><td class="right num">${money(o.total)}</td></tr>`)}</tbody></table></div>`
    : empty("No orders yet", "An order appears here after its payment is verified.", html`<a class="button primary" href="#/">Browse products</a>`)}`);
}

export async function order({ params: [code], alive, reload }) {
  const o = await get(`/api/orders/${code}`);
  if (!alive()) return;
  const waiting = o.cases.some((c) => c.status === "CancellationRequested");
  show(html`<p><a href="#/orders">All orders</a></p><div class="row between"><h1>Order ${o.orderCode}</h1>${tag(o.status)}</div><p class="lead">${o.shopName}, ${when(o.createdAt)}</p>
    <div class="split"><div><section class="panel"><h2>Items</h2><div class="table"><table><thead><tr><th>Product</th><th class="right">Price</th><th class="right">Quantity</th><th class="right">Amount</th></tr></thead><tbody>
      ${o.items.map((i) => html`<tr><td><strong>${i.name}</strong><div class="small muted">SKU ${i.sku}</div>${i.rating ? stars(i.rating)
        : o.status === "Completed" ? html`<button class="link small" data-review="${i.orderItemId}" data-name="${i.name}">Write a review</button>` : ""}</td>
        <td class="right num">${money(i.price)}</td><td class="right num">${i.quantity}</td><td class="right num">${money(i.amount)}</td></tr>`)}</tbody></table></div>
      <p class="right" style="margin-top:14px">Total <span class="total">${money(o.total)}</span></p></section>
      <section class="panel"><div class="row between"><h2>Help with this order</h2><div class="row"><button id="issue">Report an issue</button>
        ${o.status === "Confirmed" && !waiting && html`<button class="danger" id="cancel">Request cancellation</button>`}</div></div>
        ${o.cases.length ? o.cases.map((c) => html`<div style="border-top:1px solid var(--line);padding-top:14px;margin-top:14px"><div class="row between"><h3>Case ${c.caseId}</h3>${tag(c.status)}</div>${caseBody(c)}
          ${["Open", "CancellationRequested"].includes(c.status) && html`<button class="link" data-evidence="${c.caseId}">Add evidence</button>`}</div>`) : html`<p class="muted">Cases you open appear here with the replies.</p>`}</section></div>
    <aside><section class="panel"><h2>Delivery</h2><p>${o.receiverName}<br>${o.receiverPhone}<br>${o.address}</p><h2>Payment</h2><p>${o.payment?.method} ${o.payment && tag(o.payment.status)}<br><span class="small muted">${o.payment?.providerReference}</span></p></section>
      <section class="panel"><h2>Progress</h2>${history(o.history)}</section></aside></div>`);
  const evidence = { name: "evidence", label: "Evidence, such as a photo link (optional)" };
  const open = (title, text, cancellation) => askFor({ title, text, action: "Send request", fields: [{ name: "reason", label: "What happened?", type: "textarea", required: true }, ...(cancellation ? [] : [evidence])] },
    async (values) => { await post(`/api/orders/${o.orderId}/cases`, { ...values, cancellation }); toast("Your request was sent."); reload(); });
  $("#issue").onclick = () => open("Report an issue", "The shop and our support staff will see this.", false);
  if ($("#cancel")) $("#cancel").onclick = () => open("Request cancellation", "Support staff decide. It is possible only before the shop starts processing.", true);
  $$("[data-evidence]").forEach((b) => b.onclick = () => askFor({ title: "Add evidence", fields: [{ ...evidence, label: "Evidence", type: "textarea", required: true }], action: "Add evidence" },
    async (values) => { await post(`/api/cases/${b.dataset.evidence}/evidence`, values); reload(); }));
  $$("[data-review]").forEach((b) => b.onclick = () => askFor({ title: `Review ${b.dataset.name}`, action: "Publish review", fields: [
    { name: "rating", label: "Rating", value: "5", options: [["5", "5, very good"], ["4", "4, good"], ["3", "3, acceptable"], ["2", "2, poor"], ["1", "1, very poor"]] }, { name: "comment", label: "Comment (optional)", type: "textarea" }] },
  async (values) => { await post(`/api/order-items/${b.dataset.review}/review`, { rating: +values.rating, comment: values.comment }); toast("Thank you for your review."); reload(); }));
}
