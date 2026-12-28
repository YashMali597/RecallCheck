// Shared by every page: small helpers and the header.
const get = (id) => document.getElementById(id);
let person = null;  // who is signed in. The server checks this again on every request.

function add(parent, tag, text = "", className = "") {
  const element = document.createElement(tag);
  element.textContent = text;  // textContent never runs HTML hidden in the data
  if (className) element.className = className;
  parent.append(element);
  return element;
}

// Send a request. On any problem, throw an Error with a message people can read.
async function ask(path, options = {}) {
  let response, data;
  try {
    const signal = AbortSignal.timeout ? AbortSignal.timeout(20000) : undefined;
    response = await fetch(path, { signal, ...options });
    data = await response.json();
  } catch {
    throw new Error("No clear answer from the server. Please try again.");
  }
  if (!response.ok) {
    const error = new Error(typeof data.detail === "string" ? data.detail : "The server did not accept that.");
    error.status = response.status;
    throw error;
  }
  return data;
}

function send(path, body = {}) {
  return ask(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
}

function drawHeader(message = "") {
  const bar = get("bar");
  bar.textContent = "";
  add(bar, "a", "RecallCheck", "brand").href = "/";
  const nav = add(bar, "nav");
  nav.setAttribute("aria-label", "Main");
  if (person) {
    if (person.role === "manager") add(nav, "a", "Report").href = "/report-page";
    add(nav, "button", "Sign out", "link").onclick = signOut;
  } else if (location.pathname !== "/signin") {
    add(nav, "a", "Staff sign in").href = "/signin";
  }
  const text = message || (person ? `Signed in as ${person.name} (${person.role})` : "");
  if (text) add(bar, "p", text, "soft").id = "who";
}

async function loadPerson() {
  let message = "";
  try {
    person = await ask("/me");
  } catch (error) {
    person = null;
    if (error.status !== 401) message = "Staff sign-in is unavailable right now. You can still check items.";
  }
  drawHeader(message);
  document.dispatchEvent(new Event("person"));
}

async function signOut(event) {
  event.target.disabled = true;
  try {
    await send("/signout");
    location.assign("/");
  } catch (error) {
    if (error.status) person = null;  // the server answered, so this device's cookie is gone
    drawHeader(error.status ? error.message : "NOT signed out. " + error.message);
    document.dispatchEvent(new Event("person"));
  }
}

drawHeader();
loadPerson();
// The Back button can show an old copy of a page, so look again at who is signed in.
addEventListener("pageshow", (event) => { if (event.persisted) loadPerson(); });
