# syntax=docker/dockerfile:1
# The review host's image: builds the site and runs the pi reviews against the local models.
# Codex and Claude Code run on a workstation with personal logins, not here. The checkout and the
# round folder are mounted at run time (make docker-<target>); `uv sync` builds .venv there.
ARG PYTHON_IMAGE=python:3.12-slim-trixie
ARG NODE_IMAGE=node:22-trixie-slim
ARG UV_IMAGE=ghcr.io/astral-sh/uv:0.13.14

FROM ${NODE_IMAGE} AS node
FROM ${UV_IMAGE} AS uv
FROM ${PYTHON_IMAGE}

ARG PI_VERSION=1.8.0

RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates git make rsync unzip r-base-core \
    && rm -rf /var/lib/apt/lists/*

# Node from the official image; pi needs Node >= 22.19.
COPY --from=node /usr/local/bin/node /usr/local/bin/node
COPY --from=node /usr/local/lib/node_modules /usr/local/lib/node_modules
RUN ln -s ../lib/node_modules/npm/bin/npm-cli.js /usr/local/bin/npm \
    && ln -s ../lib/node_modules/npm/bin/npx-cli.js /usr/local/bin/npx \
    && npm install -g "@earendil-works/pi-coding-agent@${PI_VERSION}" \
    && npm cache clean --force

COPY --from=uv /uv /uvx /usr/local/bin/

# uv takes this Python and never downloads one; it copies from its cache in the mounted home,
# another file system than the checkout. PI_OFFLINE stops pi's update checks, not model calls.
ENV UV_PYTHON_DOWNLOADS=never \
    UV_LINK_MODE=copy \
    PI_OFFLINE=1

COPY --chmod=755 docker/prepare_pi.py /usr/local/bin/qpdac-prepare-pi
RUN Rscript --version && pi --version && uv --version && python3 --version && qpdac-prepare-pi --check
