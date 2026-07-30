const API = "../images";
const TOKEN_KEY = "imagen-token";

const query = new URLSearchParams(location.search);

function token() {
  return localStorage.getItem(TOKEN_KEY) || "";
}

function setToken(value) {
  localStorage.setItem(TOKEN_KEY, value);
}

function path(...parts) {
  return API + parts.map((part) => "/" + encodeURIComponent(part)).join("");
}

function apiUrl(absolute) {
  return API + absolute.replace(/^\/images/, "");
}

function link(page, group, id) {
  const parameters = new URLSearchParams({ group });
  if (id) parameters.set("id", id);
  return `${page}?${parameters}`;
}

async function get(url) {
  const response = await fetch(url);
  if (!response.ok) throw new Error(`${response.status} ${response.statusText}`);
  return response.json();
}

function thumbnail(href, source, label) {
  const anchor = document.createElement("a");
  anchor.href = href;
  anchor.title = label;
  const image = document.createElement("img");
  image.src = source;
  image.alt = label;
  image.loading = "lazy";
  image.className = "thumb";
  anchor.append(image);
  return anchor;
}

function fail(error) {
  document.getElementById("error").textContent = error.message;
}

function mountAuth() {
  const form = document.createElement("form");
  form.setAttribute("role", "group");
  form.setAttribute("autocomplete", "off");
  form.className = "auth";

  const input = document.createElement("input");
  input.type = "password";
  input.placeholder = "service token";
  input.setAttribute("aria-label", "Service token");
  input.setAttribute("autocomplete", "off");

  const button = document.createElement("button");
  button.type = "submit";

  function show() {
    const signedIn = token() !== "";
    input.hidden = signedIn;
    button.textContent = signedIn ? "Log out" : "Log in";
    button.className = signedIn ? "secondary" : "";
  }

  form.addEventListener("submit", (event) => {
    event.preventDefault();
    setToken(token() ? "" : input.value.trim());
    input.value = "";
    show();
  });

  show();
  form.append(input, button);
  document.getElementById("auth").append(form);
}
