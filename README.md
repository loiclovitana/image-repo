# image-service

Stores images and serves them over HTTP.

An image is identified by a group and an id. Uploading re-encodes it into three
files: the original as PNG, a main variation and an icon variation, both WebP.
Uploading over an existing id archives the previous version instead of losing
it.

## API

| Method | Path                                       | Auth  |                                     |
| ------ | ------------------------------------------ | ----- | ----------------------------------- |
| `POST` | `/images/{group}/{id}`                     | token | upload an image (multipart `file`)  |
| `GET`  | `/images`                                  |       | the groups                          |
| `GET`  | `/images/{group}`                          |       | a page of image ids in a group      |
| `GET`  | `/images/{group}/{id}.png`                 |       | the original                        |
| `GET`  | `/images/{group}/{id}.webp`                |       | the main variation                  |
| `GET`  | `/images/{group}/{id}_icon.webp`           |       | the icon variation                  |
| `GET`  | `/images/{group}/{id}/archived`            |       | the versions replaced by an upload  |
| `GET`  | `/images/{group}/{id}/archived/{filename}` |       | one archived file                   |

```bash
curl -H "Authorization: Bearer $TOKEN" \
     -F file=@icon.png \
     http://localhost:8300/images/test/masha_icon
```

## Configuration

Settings are read from a YAML file whose path comes from
`IMAREPO__YAML_SETTINGS_FILE` (default `/app/config/settings.yaml`), under the
`image_service` key. Any field can be overridden by an environment variable, for
example `IMAREPO__IMAGE_SERVICE__SERVER__AUTH__TOKEN`.

`config/settings.yaml` at the root of this repository is the default used by
`bin/run`. Two
files next to it are read if present and are never committed:

- `config/.env` — environment variables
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
```

Run with more than one worker only behind a shared filesystem: every worker
reads and writes the image directory directly.

## Web UI

A small static UI is served at `/ui/` (`/` redirects there): the groups, the
images of a group with an upload form, and one image with its archived
versions. It is plain HTML with [Pico CSS](https://picocss.com) vendored in
`src/imarepo/api/static/css`, and it calls the same HTTP API as any other client.

Uploading needs the service token. Enter it under *Service token* on a group
page; it is kept in the browser's local storage.

## Development

`bin/` and `config/` live at the root of the repository, the Python project in
`backend/`.

```bash
../bin/run      # starts the service on http://localhost:8300
../bin/type     # ruff format, ruff check, mypy
```

```bash
curl http://localhost:8300/health
docker build -t image-service backend
```
