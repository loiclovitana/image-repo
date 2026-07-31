const API = "../images";
const TOKEN_KEY = "imarepo-token";

const query = new URLSearchParams(location.search);

const path = (...parts) =>
  API + parts.map((part) => "/" + encodeURIComponent(part)).join("");

const apiUrl = (absolute) => API + absolute.replace(/^\/images/, "");

const link = (page, group, id) =>
  `${page}?${new URLSearchParams(id ? { group, id } : { group })}`;

const stamp = (seconds) => new Date(seconds * 1000).toLocaleString();

async function get(url) {
  const response = await fetch(url);
  if (!response.ok) throw new Error(`${response.status} ${response.statusText}`);
  return response.json();
}

async function post(url, file, token) {
  const body = new FormData();
  body.append("file", file);
  const response = await fetch(url, {
    method: "POST",
    headers: { Authorization: `Bearer ${token}` },
    body,
  });
  if (response.status === 401) {
    throw new Error("Log in with the service token first.");
  }
  if (!response.ok) {
    throw new Error(`Upload failed: ${response.status} ${response.statusText}`);
  }
  return response.json();
}

const page = () => ({
  error: "",
  loaded: false,
  async attempt(action) {
    try {
      this.error = "";
      await action();
    } catch (error) {
      this.error = error.message;
    }
  },
});

document.addEventListener("alpine:init", () => {
  Alpine.store("auth", {
    token: localStorage.getItem(TOKEN_KEY) || "",
    input: "",
    toggle() {
      this.token = this.token ? "" : this.input.trim();
      this.input = "";
      localStorage.setItem(TOKEN_KEY, this.token);
    },
  });

  Alpine.data("groups", () => ({
    ...page(),
    groups: [],
    init() {
      this.attempt(async () => {
        this.groups = (await get(API)).groups;
        this.loaded = true;
      });
    },
  }));

  Alpine.data("group", () => ({
    ...page(),
    group: query.get("group") || "",
    images: [],
    cursor: null,
    objectId: "",
    openId: "",
    init() {
      if (this.group) this.attempt(() => this.load());
    },
    open() {
      location.href = link("image.html", this.group, this.openId.trim());
    },
    async load() {
      const url = this.cursor
        ? `${path(this.group)}?cursor=${encodeURIComponent(this.cursor)}`
        : path(this.group);
      const result = await get(url);
      this.images.push(...result.images);
      this.cursor = result.next_cursor;
      this.loaded = true;
    },
    async reload() {
      this.images = [];
      this.cursor = null;
      this.loaded = false;
      await this.load();
    },
    async upload(form) {
      await post(
        path(this.group, this.objectId.trim()),
        this.$refs.file.files[0],
        this.$store.auth.token,
      );
      form.reset();
      this.objectId = "";
      await this.reload();
    },
  }));

  Alpine.data("image", () => ({
    ...page(),
    group: query.get("group") || "",
    id: query.get("id") || "",
    archived: [],
    version: 0,
    missing: false,
    init() {
      if (this.group && this.id) this.attempt(() => this.load());
    },
    async load() {
      this.archived = (await get(path(this.group, this.id, "archived"))).archived;
      this.loaded = true;
    },
    async replace(form) {
      await post(
        `${path(this.group, this.id)}?replace=true`,
        this.$refs.file.files[0],
        this.$store.auth.token,
      );
      form.reset();
      this.version += 1;
      this.missing = false;
      await this.load();
    },
    bust(url) {
      return this.version ? `${url}?v=${this.version}` : url;
    },
  }));
});
