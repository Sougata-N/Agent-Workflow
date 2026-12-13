# Image for the HZL_DEMO_01 data layer: validates the published artifacts, then
# serves public/ over HTTP.
#
# The base image is pinned by digest, not just by tag, so the same Dockerfile
# produces the same image next month; `3.12-slim-bookworm` moves on every
# security rebuild. To move it deliberately, resolve the new multi-arch index
# digest and change PYTHON_IMAGE here.
ARG PYTHON_IMAGE=python:3.12-slim-bookworm@sha256:44cf1793efa7c7a476bb0f2cff81443f4a072c90c1cb127e2924933daa3e8c64

# --- dependencies ------------------------------------------------------------
# Only the requirements files are copied here, so editing a script does not
# invalidate this layer and does not reinstall pandas.
# DL3006 wants a tag on the FROM line; it does not resolve the ARG above, which
# carries both the tag and the digest.
# hadolint ignore=DL3006
FROM ${PYTHON_IMAGE} AS deps
ENV PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_ROOT_USER_ACTION=ignore \
    VIRTUAL_ENV=/opt/venv \
    PATH=/opt/venv/bin:$PATH
WORKDIR /app
COPY requirements.txt requirements-dev.txt ./
RUN python -m venv "$VIRTUAL_ENV" \
    && pip install --no-cache-dir -r requirements-dev.txt

# --- build -------------------------------------------------------------------
# This project is scripts plus published artifacts, so "build" is: every script
# compiles, and the committed public/data passes the same validation CI runs.
# A tree whose data does not reconcile cannot produce an image.
# The full data refresh is NOT run here: it reads .cache/*.csv from Context Flow,
# which a clean checkout does not have and a build must not depend on.
FROM deps AS build
COPY pyproject.toml ./
COPY scripts/ scripts/
COPY tests/ tests/
COPY public/ public/
RUN python -m compileall -q scripts tests \
    && python scripts/t3_validate.py

# --- runtime -----------------------------------------------------------------
# Serving is stdlib only, so the runtime image carries neither the virtualenv
# nor the build scripts - nothing third-party is in the path that faces the
# network, and the published data is all that ships.
# hadolint ignore=DL3006
FROM ${PYTHON_IMAGE} AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1
RUN useradd --system --create-home --uid 10001 --shell /usr/sbin/nologin app
WORKDIR /app
# Owned by root and read by an unprivileged user: the server cannot rewrite the
# data it serves.
COPY --from=build --chown=root:root /app/public ./public
USER app
EXPOSE 8080
# Healthy means the data is actually being served, not merely that a port is
# open - manifest.json is the file every consumer reads first.
HEALTHCHECK --interval=30s --timeout=5s --start-period=5s --retries=3 \
    CMD ["python", "-c", "import sys,urllib.request; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8080/data/manifest.json', timeout=3).status == 200 else 1)"]
CMD ["python", "-m", "http.server", "8080", "--bind", "0.0.0.0", "--directory", "public"]
