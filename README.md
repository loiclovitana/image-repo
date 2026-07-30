# image-service

Generates images with Gemini and serves them over HTTP.

The service is generic: a request names a group, a prompt template and a set of
objects with attributes. Every object gets one image, stored under its group.


## Configuration

Settings are read from a YAML file whose path comes from
`IMAGEN__YAML_SETTINGS_FILE` (default `/app/config/settings.yaml`), under the
`image_service` key. Any field can be overridden by an environment variable, for
example `IMAGEN__IMAGE_SERVICE__GEMINI__API_KEY`.

`config/settings.yaml` in this repository is the default used by `bin/run`. Two
files next to it are read if present and are never committed:

- `config/.env` — environment variables, where the Gemini API key belongs
- `config/settings.local.yaml` — personal YAML overrides, applied on top of
  `config/settings.yaml`

In a container, mount your own file at `/app/config/settings.yaml`; the image
does not ship one.

```yaml
image_service:
  server:
    host: localhost
    port: 8300
    workers: 1
    auth:
      token: a-long-random-token

  images:
    directory_path: images
    main_size: 512
    icon_size: 128
    cache_max_age: 3600
    max_upload_bytes: 20971520

  generation:
    mode: interactive
    concurrency: 4
    batch_size: 20
    poll_interval_seconds: 60
    state_directory_path: .jobs
    system_prompt: |
      Fill the entire canvas.

  gemini:
    api_key: ...
    model: gemini-3.1-flash-image-preview
    aspect_ratio: "1:1"
    image_size: "512"
```

Run with more than one worker only behind a shared filesystem: generation
happens in the worker that received the request, and every worker polls batch
jobs.

## Web UI

A small static UI is served at `/ui/` (`/` redirects there): the groups, the
images of a group with an upload form, and one image with its archived
versions. It is plain HTML with [Pico CSS](https://picocss.com) vendored in
`src/imagen/api/static/css`, and it calls the same HTTP API as any other client.

Uploading needs the service token. Enter it under *Service token* on a group
page; it is kept in the browser's local storage.

## Development

```bash
echo 'IMAGEN__IMAGE_SERVICE__GEMINI__API_KEY=...' > config/.env
./bin/run      # starts the service on http://localhost:8300
./bin/type     # ruff format, ruff check, mypy
uv run pytest
```

```bash
curl http://localhost:8300/health
docker build -t image-service .
```
