// Routes, header and account pages.
import { $, get, icon, html, onSubmit, post, show, state, toast, empty, busy } from "./core.js";
import * as shop from "./shop.js";
import * as seller from "./seller.js";
import * as staff from "./staff.js";

const ROUTES = [
  [/^\/$/, shop.browse], [/^\/product\/(\d+)$/, shop.product], [/^\/cart$/, shop.cart],
  [/^\/buy\/(\d+)$/, shop.delivery], [/^\/checkout\/([\w-]+)$/, shop.checkout],
  [/^\/orders$/, shop.orders], [/^\/orders\/([\w-]+)$/, shop.order],
  [/^\/sign-in$/, signIn], [/^\/register$/, register],
  [/^\/seller$/, seller.home], [/^\/seller\/listings$/, seller.listings], [/^\/seller\/listings\/(new|\d+)$/, seller.editor],
  [/^\/seller\/stock$/, seller.stock], [/^\/seller\/orders$/, seller.orders], [/^\/seller\/cases$/, seller.cases],
  [/^\/seller\/report$/, seller.report],
  [/^\/admin$/, staff.revisions], [/^\/admin\/shops$/, staff.shops], [/^\/admin\/accounts$/, staff.accounts],
  [/^\/support$/, staff.cases], [/^\/manager$/, staff.report],
];
const WORK = {
  Administrator: [["/admin", "Listings to review"], ["/admin/shops", "Shops"], ["/admin/accounts", "Accounts"]],
  "Support Staff": [["/support", "Support cases"]], Manager: [["/manager", "Reports"]],
  seller: [["/seller", "Shop"], ["/seller/listings", "Listings"], ["/seller/stock", "Stock"], ["/seller/orders", "Orders"],
    ["/seller/cases", "Cases"], ["/seller/report", "Report"]],
};

let current = 0;
async function open() {
  const [path, search = ""] = (location.hash.slice(1) || "/").split("?");
  const visit = ++current, alive = () => visit === current;
  header(path);
  const [pattern, page] = ROUTES.find(([p]) => p.test(path)) ?? [];
  if (!page) return show(empty("Page not found", "This address does not exist.", html`<a class="button" href="#/">Browse products</a>`));
  document.title = "Northfield Marketplace";
  try {
    state.catalogue ??= await get("/api/catalogue");
    if (path === "/") shop.placeholder();
    await page({ params: pattern.exec(path).slice(1), query: new URLSearchParams(search), alive, reload: open });
    if (alive() && path !== "/") { $("#main").focus({ preventScroll: true }); scrollTo(0, 0); }
    document.title = `${$("#main h1")?.textContent.trim() || "Shop"} | Northfield`;
  } catch (error) {
    if (!alive()) return;
    if (error.code === 401) {
      sessionStorage.setItem("after", location.hash);
      location.hash = "#/sign-in";
    } else show(empty("This page cannot be shown", error.message, html`<a class="button" href="#/">Browse products</a>`));
  }
}

function header(path) {
  const a = state.account;
  $("#account").innerHTML = String(a ? html`
    ${a.customer && html`<a class="wide" href="#/orders">${icon("orders")}Orders</a><a class="wide" href="#/cart">${icon("cart")}Cart<span class="count">${state.cartCount}</span></a>`}
    ${a.seller && html`<a href="#/seller">${icon("shop")}My shop</a>`}
    <button id="sign-out" title="${a.displayName}">Sign out</button>`
    : html`<a href="#/register">Register</a><a class="button" href="#/sign-in">Sign in</a>`);
  const links = a ? [...(WORK[a.role] ?? []), ...(a.seller ? WORK.seller : [])] : [];
  $("#work").hidden = !links.length;
  $("#work").innerHTML = String(html`<div class="wrap">${links.map(([to, text]) => html`<a href="#${to}"
    ${path === to ? html`aria-current="page"` : ""}>${text}</a>`)}</div>`);
  const tabs = [["/", "Shop", "home"], ["/orders", "Orders", "orders"], ["/cart", "Cart", "cart"]];
  $("#tabs").hidden = !a?.customer;
  $("#tabs").innerHTML = String(html`${tabs.map(([to, text, name]) => html`<a href="#${to}" ${path === to ? html`aria-current="page"` : ""}>${icon(name)}${text}
    ${name === "cart" && state.cartCount > 0 && html`<span class="count">${state.cartCount}</span>`}</a>`)}`);
  const out = $("#sign-out");
  if (out) out.onclick = () => busy(out, async () => { await post("/api/sign-out"); await refresh(); location.hash = "#/"; toast("You are signed out."); });
}

async function refresh() {
  Object.assign(state, await get("/api/me"));
  header((location.hash.slice(1) || "/").split("?")[0]);
}
addEventListener("cart", (event) => { state.cartCount = event.detail; header(location.hash.slice(1)); });

async function entered(account) {
  await refresh();
  const after = sessionStorage.getItem("after");
  sessionStorage.removeItem("after");
  const work = { Administrator: "#/admin", "Support Staff": "#/support", Manager: "#/manager" }[account.role];
  location.hash = after || work || (account.seller ? "#/seller" : "#/");
}

function signIn() {
  show(html`<div class="panel narrow"><h1>Sign in</h1><form class="stack">
    <label>Email<input name="email" type="email" autocomplete="username" required></label>
    <label>Password<input name="password" type="password" autocomplete="current-password" required></label>
    <p class="error" role="alert"></p><button class="primary">Sign in</button>
    <p class="small">New here? <a href="#/register">Create an account</a></p></form></div>`);
  onSubmit($("#main form"), async (values) => entered((await post("/api/sign-in", values)).account));
}

function register() {
  show(html`<div class="panel narrow"><h1>Create an account</h1><form class="stack">
    <label>I want to<select name="profile"><option value="Customer">Buy products</option><option value="Seller">Open a shop</option></select></label>
    <label>Full name<input name="displayName" autocomplete="name" required maxlength="100"></label>
    <label>Phone number<input name="phoneNumber" type="tel" autocomplete="tel" required maxlength="20"></label>
    <label>Email<input name="email" type="email" autocomplete="username" required></label>
    <label>Password, at least 8 characters<input name="password" type="password" autocomplete="new-password" minlength="8" required></label>
    <p class="error" role="alert"></p><button class="primary">Create account</button>
    <p class="small">Already registered? <a href="#/sign-in">Sign in</a></p></form></div>`);
  onSubmit($("#main form"), async (values) => entered((await post("/api/register", values)).account));
}

addEventListener("hashchange", () => { $("#dialog").close(); open(); });
globalThis.history.scrollRestoration = "manual";
shop.searchBar();
await refresh().catch((error) => toast(error.message));
open();
