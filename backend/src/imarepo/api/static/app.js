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
    init() {
      if (this.group) this.attempt(() => this.load());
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
      const body = new FormData();
      body.append("file", this.$refs.file.files[0]);
      const response = await fetch(path(this.group, this.objectId.trim()), {
        method: "POST",
        headers: { Authorization: `Bearer ${this.$store.auth.token}` },
        body,
      });
      if (response.status === 401) {
        throw new Error("Log in with the service token first.");
      }
      if (!response.ok) {
        throw new Error(`Upload failed: ${response.status} ${response.statusText}`);
      }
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
    init() {
      this.attempt(async () => {
        this.archived = (await get(path(this.group, this.id, "archived"))).archived;
        this.loaded = true;
      });
    },
  }));
});
