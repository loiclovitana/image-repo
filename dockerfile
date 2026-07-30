ARG APP_DIR='/app'

# Build stage
FROM python:3.13.2-slim AS build

# App directory
ARG APP_DIR
WORKDIR $APP_DIR

# UV env vars
ENV \
    UV_VERSION='0.9.26' \
    UV_INSTALL_DIR='/usr/local/bin' \
    UV_SYSTEM='true'

# Use bash as the shell for running commands
SHELL ["/bin/bash", "-c"]

# Install system dependencies
RUN apt update \
    && apt -y upgrade \
    && apt -y install --no-install-recommends \
        curl \
    && rm -rf /var/lib/apt/lists/*

# Install uv (Python package/dependency manager)
RUN set -o pipefail \
    && curl -LsSf \
        "https://astral.sh/uv/$UV_VERSION/install.sh" \
    | sh

# Install python dependencies
COPY pyproject.toml .
COPY uv.lock .
COPY README.md .
RUN uv sync --locked --no-install-project

# Copy full app source and install it
COPY src/ src/
RUN uv sync --locked

# Fail the build if linter is not happy
RUN uv run ruff format --check
RUN uv run ruff check
RUN uv run mypy src/

RUN uv sync --locked --no-dev

# Final stage
FROM python:3.13.2-slim AS dist

# App directory
ARG APP_DIR
WORKDIR $APP_DIR

# Install runtime dependencies
RUN apt update \
    && apt -y upgrade \
    && rm -rf /var/lib/apt/lists/*

# Copy venv from previous step
COPY --from=build \
    "$APP_DIR/.venv" \
    "$APP_DIR/.venv"
# Copy app code from previous step
COPY --from=build \
    "$APP_DIR/src" \
    "$APP_DIR/src"

# Add venv to path
ENV PATH="$APP_DIR/.venv/bin:$PATH"

CMD ["imagen-api"]
