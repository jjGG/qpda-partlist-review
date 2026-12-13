# Running reviews

A review is one agent run on one run of one tool: the sections of one chapter that one session covers. It starts in a fresh directory that holds a read-only copy of the tool's code at the pinned commit, from one prompt that holds everything else the agent reads. The reviewer's own instruction files, skills, memories and MCP servers are switched off. The agent needs no network and never installs or runs the tool's code.

Each review saves four files in `reviews/<tool>/<run>/<harness>-<model>/` of the current [review round](#review-rounds):

- `prompt.md`: the prompt
- `report.md`: the report
- `session.jsonl`: what the agent read and did
- `run.json`: model, harness version, commit of this repository, result of the prompt check

## Setup

```bash
uv sync --group dev --group workflow --group docs
```

`qpda` is this repository's command line; `.venv/bin/qpda --help` lists its commands. `workflow.smk` schedules reviews for the models and tools in [review-grid.yaml](https://github.com/wolski/qpda-partlist-review/blob/main/config/review-grid.yaml).

## Review rounds

A round is one folder outside git, named by its start date, e.g. `2026-12-11`, holding `reviews/` with every run of that round. `reviews` in the checkout is a link to it; the grid refuses to run without the link. A new round starts empty, so every review runs again at that round's pins.

```bash
make round ROUND=/path/to/rounds/2026-12-22   # creates the folder if new and links reviews to it
```

Two machines share a round. The review host runs the local models with pi, holds the main copy of every round and builds the site; a workstation runs Codex and Claude Code with personal logins. Each writes only its own run folders, named by harness and model, so copying new runs both ways never overwrites one.

| Step | Review host | Workstation |
| --- | --- | --- |
| Reviews | `make docker-grid HARNESSES='[pi]'` | `make grid HARNESSES='[codex, claude-code]'` |
| Exchange runs | | `make sync-round`, with `QPDA_SYNC_TARGET=<user>@<host>:<round folder>` |
| Site | `make publish-site`, with `QPDA_SITE_DIR=<folder the web server serves>` | |

An adversary review whose report comes from the other machine runs once a sync has brought that report. Exchange runs while no grid is running.

1. Commit. `run.json` records the commit and whether the tree had uncommitted changes, the only link between a report and the skill version that wrote it
2. Run the grid on both machines, `make sync-round`, run both again for the adversary reviews, sync again
3. On the review host: `make docker-snapshot` writes `build/snapshots/qpdac-reviews-<date>.zip`; copy it into the B-Fabric ProteoBench project as a backup
4. `make publish-site`: the site serves every zip in `build/snapshots/` under `rounds/`, linked as Review rounds
5. `git tag round-<date>` and push the tag

The zips move to Zenodo once the reviews have improved and the tool developers have given feedback.

The zip holds `reviews/<tool>/` for each tool in `tools/`, the export `qpdac.json` and a README with the commit, layout and licence. `qpda snapshot` writes nothing when a run lacks its session or a file names a local model host: an FGCZ compute node (`fgcz-c-*`) or a host of the pi providers.

Until the zip exists, the round folders are the only copy:

- Snakemake treats a missing session as an unfinished review and runs it again; adversary reviews read it
- `qpda run` refuses a run folder that holds a session; `--force` replaces it
- Snakemake deletes a job's outputs, session included, before rerunning it with `-f` or `-R`: snapshot first

## Running in Docker

Install the image once with `./bin/qpdacdock update`. From the checkout root in each new Bash or tmux shell, preview the round you want to run. Use the same round name on both machines.

```bash
source ./setup.sh 2026-12-12-entrypoints
```

**`source ./setup.sh`** adds the launcher to this shell, checks that `../pi-agent/models.json` exists and is readable, then previews the grid. A name selects or creates `../rounds/<name>`. Omit it to keep the selected round. Switch rounds only when the grid is idle.

**`qpdacdock grid all`** starts Qwen and DeepSeek through pi on this machine. Codex and Claude Code use your workstation logins. If the preview lists completed reviews, check the reasons before starting.

**`qpdacdock update`** verifies the latest GitHub image before switching `qpdac:current`. Standards and prompts come from the mounted checkout, so those edits need no image update.

Setup uses `../home` for `QPDAC_HOME`, `../pi-agent` for `PI_AGENT_DIR` and `../site` for `QPDA_SITE_DIR`. Export a different path before sourcing to override a default. Keep provider settings and credentials outside Git.

- `make docker-<target>` runs `make <target>` in it, as the calling user, with the checkout and the round folder at their host paths; `uv sync` builds `.venv` in the checkout
- Its home is `~/.qpdac-home` (`QPDAC_HOME`), for uv's cache; the pi agent folder (`PI_AGENT_DIR`, default `~/.config/qpda/pi-agent`) is mounted writable, since pi keeps its trust file there
- Docker mounts only what its daemon can read: where homes are on NFS, put the checkout, the rounds, `QPDAC_HOME` and `PI_AGENT_DIR` on a local disk
- No Codex and no Claude Code in the image: their logins are personal

## The grid

```bash
.venv/bin/snakemake -s workflow.smk -n                                              # what would run
.venv/bin/snakemake -s workflow.smk -j 6 --resources qwen=2 deepseek=2 codex=2
.venv/bin/snakemake -s workflow.smk -f reviews/<tool>/<run>/<label>/report.md -j 1   # redo one review
```

The default target reads the tool entries in `tools/` when it starts and runs their missing reviews with the default models. The `all` target builds the site, and with it every review of every model, every adversary review and the repository statistics. Each tool gets the runs of the chapters its entry names; sections it excludes are reviewed and left out of its scores only.

| Setting | Where | What it does |
| --- | --- | --- |
| `models` | `config/review-grid.yaml` | The reviewing models, in the order of the adversary ring |
| `default_primary: false` | per model | Reserves a model for explicit targets and `all` |
| `local_endpoint` | per local model | Names its endpoint resource; `--resources qwen=2 deepseek=2` allows two jobs per endpoint |
| `effort` | per Claude Code model | Effort level, recorded in `run.json` |
| `tools` | `config/review-grid.yaml` | `all` (every entry in `tools/`) or a list of tool ids |
| `harnesses` | `config/review-grid.yaml`, or `--config 'harnesses=[pi]'` | `all` or the harnesses this machine runs; reviews and adversary reviews of other harnesses are left to the other machine |
| `timeout_min` | `config/review-grid.yaml` | Stops a hung run and counts it as failed |
| `pi_agent_dir` | `config/review-grid.yaml` | pi agent folder with the local providers; every run redacts their hosts |
| `--resources codex=2` | command line | Limits how many Codex runs are active at once |

- Finished reviews are kept: editing a tool entry, the chapters or a prompt reruns nothing. Rerun on purpose with `-f <report>` or `-R review`
- Logs are in `logs/<rule>/`; a failed run keeps its run directory, which the log names
- Put explicit targets before `--resources`, which takes every following word as a resource. In zsh, keep several targets in an array (`"${targets[@]}"`)
- With Snakemake metadata from before the move into `config/`, add `--rerun-triggers code mtime params software-env`, or the moved manifest reschedules finished reviews

## One review

```bash
.venv/bin/qpda run <tool> <run> --harness pi --model <provider>/<model>
.venv/bin/qpda run <tool> <run> --harness claude-code --model <claude model> --effort medium
.venv/bin/qpda run <tool> <run> --harness codex --model <openai model>
```

`qpda run` renders the prompt, copies the code into a fresh run directory, starts the harness, checks the report and the prompt, redacts local paths and saves the four files.

A fresh report must give one verdict, Y, N or NA, per standard of the run's sections and answer every feature row of those sections. It lists each component configured for the run once, with its repository, version and the commit `qpda clone` resolved. Every feature link must start with `<repository>/blob/<commit>/` of a listed component, or the report is not saved.

## Adversary reviews

An adversary review tries to refute one report. Its prompt adds the report, the report's prompt check, the scope and a digest of the review session, one line per tool call. It opens every cited line and marks each verdict as confirmed or disputed, and each found feature as confirmed or a false claim.

```bash
.venv/bin/qpda run <tool> <run> --kind adversary \
  --report reviews/<tool>/<run>/<label>/report.md --harness pi --model <provider>/<model>
```

- Saved in `adversary/<harness>-<model>/` below the checked run
- Never by the model that wrote the report: the models in `config/review-grid.yaml` form a ring, and each model's reports are checked by the next
- The runner checks that the report names the review it received, agrees with the measured prompt check, and has one check per verdict and per found or proposed feature. For reports saved earlier, the comparison shows unchecked items
- Only runs with a `prompt.md` can be checked

## Clones and prompts

```bash
.venv/bin/qpda clone [<tool> ...]     # check out each component once; default: every tool
.venv/bin/qpda prompts                # write every review prompt to build/prompts/<tool>/<run>.md
.venv/bin/qpda render-prompt <tool> <run>
```

- `qpda clone` checks out each component of a [tool entry](tool-entry.md) at its pinned version into `clones/<tool>/<component>/` (git-ignored) and records the resolved commits in `clones/<tool>/clones.json`
- A clone is kept until its pin changes. `qpda run` clones what is missing, under a lock, so a grid needs no separate setup
- Each run gets a read-only copy of the working trees, without `.git`, in `./src/<component>`
- The prompt of a tool and run is the same for every model, plain Markdown in five parts: Task; Rules, the review skill's `SKILL.md`; Standards, the chapter's intro and the full text of the run's sections without their references, links or anchors; Feature rows; and Report template. It needs nothing outside itself and the code. The skill in `skills/` stays the source
- `qpda check-prompt <run dir>` compares the session's first user message with `prompt.md`; `qpda run` does this itself and writes the result to `run.json`

## Redaction and export

- Run directory, home directory and this repository's folder become `<run-dir>`, `<home>` and `<repository>`
- Hosts of the pi providers become `<pi-provider-host>` in every run. They are read from the pi agent folder: `--pi-agent-dir`, else `$PI_CODING_AGENT_DIR`, else `~/.pi/agent`; the workflow sets the variable from `pi_agent_dir`
- Codex runs also lose the account and user ids in the session metadata
- `qpda export` writes the chapters, sections, standards and runs, the tables cell by cell, the active tool entries and every review the comparison shows to `qpdac.json`, in the structure of `schema/qpdac.schema.json`. It computes the scores, so every reader shows the same numbers

## The site

```bash
make build-web                                                # build the viewer into the Python package
make docs                                                     # build the guides, publish build/site/
make docs-serve                                               # look at it on localhost:8102
QPDA_DEPLOY_TARGET=user@web-host.example.org:/srv/www/site/ .venv/bin/qpda deploy
```

The published site in `build/site/` has three parts:

- the comparison viewer at the root: Overview, Comparison, Reviews, Disagreements, Tool configurations, Features catalog and Tables, which shows each table in `config/` as its file holds it
- `data/qpdac.json`, the export the viewer reads
- `docs/`, the guides and every report page

How it is built:

- `qpda site` stages the guides and every report of an active tool, with its session and `run.json`, in `docs/site-src/`; [Zensical](https://zensical.org/docs/setup/basics/) renders them into `docs/site/` with `docs/mkdocs.yml`
- `qpda publish build/site` copies the viewer, writes the export, copies the guides, and copies the round zips from `build/snapshots/` into `rounds/` with an index page. The zips must be in the site: `qpda deploy` deletes what the site lacks
- The viewer is a TypeScript application in `viewer/`, built with Vite. `make build-web` copies the bundle into `src/qpda_partlist_review/viewer/web/`, which is committed; `make check-web-assets` fails when it differs from the sources. `npm --prefix viewer run dev` serves it with live reload
- The build is not strict: model-written text such as `[3-6]` in a search pattern reads as a broken link. A test checks the links of the hand-written pages instead
- Report pages show the results first and the prompt and command log last. Text a browser would read as an HTML tag is escaped, so `<run-dir>` stays visible and a report cannot inject markup. The files under `reviews/` stay as the agents wrote them
- `qpda deploy` copies `build/site/` with rsync over SSH and makes the files readable for the web server. The target comes from `QPDA_DEPLOY_TARGET` or `--target` and is not stored in this repository

## How each harness is isolated

### Claude Code

```bash
claude -p --setting-sources project,local --permission-mode acceptEdits \
  --allowedTools "Read,Glob,Grep,Write,Edit,Bash(ls *),..." --strict-mcp-config \
  --system-prompt-snapshot on --model <model> \
  --output-format stream-json --verbose "<prompt>"
```

| Flag | Effect |
| --- | --- |
| `--setting-sources project,local` | Leaves out the user's CLAUDE.md, skills, hooks and plugins, and keeps the subscription login. `--bare` would do the same but accepts only an API key |
| `--strict-mcp-config` | With no config file, loads no MCP server |
| `--allowedTools` | Allows reading and writing the report. Everything else is refused, which keeps the tool's code from being installed or run and the network unused |
| `--system-prompt-snapshot on` | Writes the full context into the session file |

### pi, for local models

```bash
pi -p --no-context-files --no-skills --no-extensions --no-mcp \
  --no-prompt-templates --agent-dir <pi agent dir> --session-dir <run>/session \
  --model <provider>/<model> "<prompt>"
```

pi runs with a separate agent directory, so local host names stay out of the session files. Give the providers neutral names there:

```json
{
  "providers": {
    "local-qwen": {
      "name": "Local Qwen",
      "baseUrl": "http://gpu-host.example.org:8002/v1",
      "api": "openai-completions",
      "apiKey": "<key>",
      "models": [{"id": "Qwen/Qwen4-35B-A3B-FP8", "name": "qwen4", "contextWindow": 1048576, "maxTokens": 65536}]
    }
  }
}
```

Set `maxTokens`: without it pi allows a custom model 16384 output tokens per reply, and a report on a chapter with many standards is cut off.

pi has no command allowlist and no network sandbox. For local models the rules against running the tool's code and using the network are instructions in the prompt, and the adversary review reports a session that broke them.

### Codex

```bash
codex exec --ignore-user-config --skip-git-repo-check -s workspace-write \
  -c approval_policy="never" \
  -m <model> --json "<prompt>"
```

Codex runs with `HOME` set to a directory that holds only `.codex/auth.json`, a link to the login. `--ignore-user-config` alone still loads `~/.codex/AGENTS.md` and the skills in `~/.agents/skills`. The sandbox allows writing in the run directory and no network.
