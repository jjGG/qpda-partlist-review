VENV_BIN := .venv/bin
IMAGE ?= qpdac
QPDAC_HOME ?= $(HOME)/.qpdac-home
QPDAC_ENDPOINTS ?= $(abspath ../endpoints.json)
HARNESSES ?= all
SET_ARG = $(if $(SET),--set "$(SET)")
ROUND_ROOT = $(if $(wildcard output),output,reviews)
# The image runs as the calling user with the checkout and the round folder at their host paths.
# Its home holds uv's cache. Pi settings live in memory until the container exits.
# Docker mounts only folders its daemon can read: on a host whose homes are on NFS, keep the
# checkout, the round, QPDAC_HOME and QPDAC_ENDPOINTS on a local disk.
# USER names the caller for getpass, since the image has no passwd entry for the host's uid.
DOCKER_RUN = test -s "$(QPDAC_ENDPOINTS)" && mkdir -p "$(QPDAC_HOME)" && docker run --rm --user $$(id -u):$$(id -g) \
	--env HOME=/home/qpdac --env USER=$$(id -un) --volume "$(QPDAC_HOME):/home/qpdac" \
	--volume "$(abspath $(QPDAC_ENDPOINTS)):/run/qpdac-endpoints.json:ro" \
	--tmpfs "/home/qpdac/.config/qpda/pi-agent:mode=0700,uid=$$(id -u),gid=$$(id -g)" \
	--volume $(CURDIR):$(CURDIR) --volume "$(realpath $(ROUND_ROOT)):$(realpath $(ROUND_ROOT))" \
	--workdir $(CURDIR) $(IMAGE):current qpdac-prepare-pi /run/qpdac-endpoints.json

.DEFAULT_GOAL := help
.PHONY: help sync sync-web format format-check lint typecheck deps test check-web test-web build-web \
	check-web-assets build docs docs-serve check audit clean round round-check grid sync-round snapshot \
	image publish-site

help:  ## Show developer commands
	@grep -E '^[a-zA-Z_-]+:.*?## ' $(MAKEFILE_LIST) \
		| awk 'BEGIN{FS=":.*?## "}{printf "  \033[36m%-14s\033[0m %s\n", $$1, $$2}'

sync:  ## Synchronize the locked development environment
	uv sync --frozen --group workflow --group docs
	$(MAKE) sync-web

sync-web:  ## Install the locked viewer dependencies
	npm --prefix viewer ci

format:  ## Format and autofix source and tests
	$(VENV_BIN)/ruff format src tests
	$(VENV_BIN)/ruff check --fix src tests

format-check:  ## Check formatting without changing files
	$(VENV_BIN)/ruff format --check src tests

lint:  ## Run Ruff lint checks
	$(VENV_BIN)/ruff check src tests

typecheck:  ## Run standard Pyright in strict mode
	$(VENV_BIN)/pyright

deps:  ## Validate dependency declarations
	$(VENV_BIN)/deptry .

test:  ## Run tests with branch coverage
	$(VENV_BIN)/pytest --cov --cov-branch

check-web:  ## Type-check the viewer in strict mode
	npm --prefix viewer run check

test-web: check-web  ## Run the viewer tests
	npm --prefix viewer test

build-web:  ## Build the viewer and copy it into the Python package
	npm --prefix viewer run sync

check-web-assets:  ## Verify the packaged viewer matches its sources
	npm --prefix viewer run check:assets

build:  ## Build the distributions and inspect the wheel
	uv run --frozen python scripts/package_smoke.py

docs:  ## Build the guides and publish viewer, export and guides into build/site/
	$(VENV_BIN)/qpdac build-site $(SET_ARG)

docs-serve:  ## Serve the published site locally
	$(VENV_BIN)/qpdac view

check:  ## Run every merge-blocking quality gate: both hook stages, as CI does
	uv run --frozen pre-commit run --hook-stage pre-commit --all-files
	uv run --frozen pre-commit run --hook-stage pre-push --all-files

audit:  ## Audit the locked dependencies for known vulnerabilities
	uv run --frozen pre-commit run dependency-audit --hook-stage manual --all-files

round:  ## Point reviews at a round's folder, created if new: make round ROUND=<folder>
	@test -n "$(ROUND)" || { echo "usage: make round ROUND=<round folder>"; exit 2; }
	@test ! -e reviews -o -L reviews || { echo "reviews is a folder, not a round link"; exit 2; }
	mkdir -p "$(ROUND)/reviews"
	ln -sfn "$(abspath $(ROUND))/reviews" reviews

round-check:
	@test -d output || test -L reviews || { echo "reviews is no round link: make round ROUND=<round folder>"; exit 2; }

grid: round-check  ## Run this machine's reviews: make grid HARNESSES='[pi]'
	HARNESSES='$(HARNESSES)' $(VENV_BIN)/qpdac grid review $(SET_ARG)

sync-round: round-check  ## Merge round manifests and copy new runs both ways
	@test -n "$$QPDA_SYNC_TARGET" || { echo "set QPDA_SYNC_TARGET=<user>@<host>:<round>"; exit 2; }
	$(VENV_BIN)/qpdac sync-round "$$QPDA_SYNC_TARGET" $(SET_ARG)

snapshot: round-check  ## Write the round's zip into build/snapshots/; on the review host: make docker-snapshot
	$(VENV_BIN)/qpdac snapshot $(SET_ARG)

image:  ## Pull and verify the GitHub image on this machine
	IMAGE="$(IMAGE)" ./bin/qpdacdock update

docker-%: round-check  # Run a target in the image: make docker-docs, make docker-grid
	$(DOCKER_RUN) sh -c "uv sync -q --frozen --group workflow --group docs && make $* HARNESSES='$(HARNESSES)' SET='$(SET)'"

publish-site: round-check  ## Review host: pull, build the site in the image, copy to $$QPDA_SITE_DIR
	@test -n "$$QPDA_SITE_DIR" || { echo "set QPDA_SITE_DIR=<folder the web server serves>"; exit 2; }
	git pull --ff-only
	$(MAKE) docker-docs
	rsync -a --delete build/site/ "$$QPDA_SITE_DIR/"
	chmod -R u=rwX,go=rX "$$QPDA_SITE_DIR"

clean:  ## Remove generated build and quality artifacts
	$(VENV_BIN)/python -c "import shutil, sys; [shutil.rmtree(path, ignore_errors=True) for path in sys.argv[1:]]" \
		build dist .pytest_cache .ruff_cache docs/site-src docs/site docs/.cache
