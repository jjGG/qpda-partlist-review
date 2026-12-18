# Running reviews

The **grid** lists who reviews what. Each job pairs one tool, one run (a group of standards) and one model. Each round records which models are expected to review the code.

## Choose a comparison set

The default `qpda` compares proteomics downstream analysis tools. Select `data_import` for APB2, ProteoBridge and the three scientific data importers.

Select `ropensci_stats` to compare the standalone prolfqua R package with [26 packages approved by rOpenSci](https://github.com/ropensci/software-review/issues?q=is%3Aissue%20label%3Astats%20label%3A6%2Fapproved). All 27 packages receive **General** and **Software packaging and usability** reviews. [prolfqua](https://github.com/ropensci/software-review/issues/833) shares **Regression** with five peers and **Exploratory data analysis** with six. **Unsupervised learning** covers only canaper, dfms and QuadratiK. Each model gets 97 reviews.

With independent outputs, `--set all` schedules each set separately. ProteoBridge has five runs per reviewer in `qpda` and three in `data_import`. Each set keeps its own evidence, including both General runs.

```sh
qpdac grid review --dry-run
qpdac grid review --set data_import --dry-run
qpdac grid review --set ropensci_stats --dry-run
qpdac grid all --set all --dry-run
```

The stage and the set are independent. `qpdac grid all --set data_import` schedules jobs for that comparison and rebuilds the shared site from all eligible evidence, even when the selected jobs are complete. Use `qpdac build-site` to refresh the site alone after a sync. Bulk `qpdac clone` and `qpdac prompts` accept the same set selection. A single `qpdac run` still takes a tool and a run.

## Review pipeline

Install the workflow and documentation tools once with `uv sync --frozen --group workflow --group docs` from the repository root. [Select a round](#review-rounds) to tell QPDAC where to save reports.

```mermaid
---
config:
    flowchart:
        nodeSpacing: 16
        rankSpacing: 24
        subGraphTitleMargin:
            bottom: 20
        padding: 6
        wrappingWidth: 310
---
flowchart TD
    accTitle: Review pipeline
    accDescr: Activate the environment and preview the jobs. The full grid runs reviews and checks alongside repository statistics, then builds the local site. Inspect the result before publishing.

    activate["<b>Activate the environment</b><br/><code>source .venv/bin/activate</code>"]
    preview["<b>Preview the jobs</b><br/><code>qpdac grid all --dry-run</code>"]
    prompts["<b>Inspect prompts (optional)</b><br/><code>qpdac clone</code><br/><code>qpdac prompts</code>"]
    subgraph grid["<code>qpdac grid all</code>"]
        review["<b>Review and check each report</b><br/><code>qpdac grid adversary</code>"]
        profile["<b>Collect repository statistics</b><br/><code>qpdac grid profile</code>"]
        build["<b>Score and build the local site</b><br/><code>qpdac build-site</code>"]
        review & profile --> build
    end
    view["<b>Inspect the local site</b><br/><code>qpdac view</code>"]
    publish["<b>Publish saved evidence</b><br/><code>qpdac publish-result</code>"]
    ui["<b>Install verified UI</b><br/><code>qpdac install-viewer</code>"]
    server["MethodMark static site"]

    activate --> preview
    activate -.-> prompts
    preview --> review & profile
    build --> view
    review -.-> publish
    publish --> server
    ui --> server
```

**`qpdac grid all`** runs the shaded steps in one Snakemake workflow. It schedules **review → adversary check** for each report, updates repository statistics and builds the local site.

- `source .venv/bin/activate` selects this checkout’s Python and QPDAC.
- `qpdac grid all --dry-run` lists pending jobs without starting them.
- `qpdac clone` clones each tool’s Git repositories into `clones/<tool>/<component>/` and checks out the tag or commit specified in `tools/<tool>.yaml`.
- `qpdac prompts` writes one Markdown prompt per tool and run to `build/prompts/<tool>/<run>.md`.
- `qpdac grid adversary` runs the same workflow through the checks. Each check can start as soon as its own `report.md` and `session.jsonl` are ready, while other reviews continue.
- `qpdac grid profile` collects repository statistics and citation counts.
- `qpdac build-site` scores saved reports and writes the site to `build/site/`.
- `qpdac view` serves the local site at `localhost:8102`.
- `qpdac build-site --viewer-only` previews saved comparisons with the packaged viewer. Use `qpdac import-history` explicitly for local results that predate numbered releases.

**For reviews and checks, run `qpdac grid adversary` once.** Skip `qpdac grid review` unless you want to stop after primary reviews.

## Scan features

**`qpdac grid features`** asks each selected primary model what users can do with each tool. It runs separately from `qpdac grid all`. Each scan covers all components of one tool in one comparison set. It never schedules a standards review or adversary check.

```sh
qpdac render-prompt prolfqua_r features --set ropensci_stats
qpdac grid features --set ropensci_stats --dry-run
qpdac grid features --set ropensci_stats
qpdac build-site --set ropensci_stats
```

Use `--set all` for all three sets. The grid uses the same round roster and host filters as reviews. For example, `HARNESSES='[claude-code]'` selects Claude where it is a primary reviewer. In Docker, `qpdacdock grid features --set ropensci_stats` selects the local models.

Open **Features** to see the public interfaces, evidence and proposals. The scanner discovers capabilities even with an empty list. For each approved ID it reports **found**, **not found** or **unclear**. A dash means **unchecked**. The findings never change scores.

To accept a proposal, add its stable ID and definition to `config/features.tsv` and select it in `config/set_features.tsv`. Leave the tool blank for a set-wide row or name individual members on separate lines. A feature can belong to several sets and its standards section can be blank. Repeating the grid scans only tools whose inputs changed or whose scan never finished.

Each model saves `features.md`, `prompt.md`, `session.jsonl` and `run.json` under `output/<set>/reviews/<tool>/features/<set>/<revision>/<reviewer>/`. The prompt preserves the source commits, selected feature definitions and skill instructions. Each revision keeps its own folder. Rebuilding the site includes current scans in the data release.

### Check saved feature scans

Run a pilot or check every completed scan. The feature adversary uses the reviewer named by `feature_adversary` in `config/review-grid.yaml`. Qwen checks both Qwen and DeepSeek scans in a fresh Pi session per scan. The viewer labels same-model and cross-model checks separately.

```sh
qpdac grid feature-adversary --set all --dry-run
qpdac grid feature-adversary --set data_import --tools apb2,lightr,proteobridge
qpdac grid feature-adversary --set all
```

The grid skips missing primaries and completed checks. Running it again retries incomplete or invalid checks. The stage never schedules discovery or chapter reviews. Each check lives below the original scan in `adversary/<checker>/<revision>/`. A change to the primary evidence or checker task requires a new check.

The checker can read the pinned source and original claims, save verdicts and run the draft validator. Python AST and R parsing supply advisory function ranges in `structural.json`. The Docker image includes R. Without Rscript, R locations remain unresolved. No reviewed code runs. A matching function can still reject the operation.

The reviewer records one verdict for every interface, feature and proposal. A contradiction needs a correction. Insufficient evidence needs an explanation of the gap. Open a feature cell for the original finding, check and pinned references. Unchecked findings remain visible. Feature verdicts have no effect on chapter scores.

After building the local site for all sets, run `uv run --frozen python scripts/feature_consolidation/consolidate.py`. Open `build/feature-draft.html` to filter proposals by verdict and reviewer pairing. Related claims stay together for comparison. The draft leaves the catalogue unchanged.

## Run a comparison with Gemini

Use [Google Antigravity CLI](https://antigravity.google/docs/getting-started/?tab=cli) on macOS or Linux. Run `agy` once to sign in, check `/usage`, then exit. Install QPDAC from the repository root.

```bash
uv venv
source .venv/bin/activate
uv pip install -e .
```

Choose **one** set. `qpdac gemini` runs the same Snakemake workflow as `qpdac grid review` with one Gemini model and one job at a time. It leaves your current round selected.

| Comparison | Command |
| --- | --- |
| Scientific data import | `qpdac gemini --set data_import` |
| Proteomics downstream analysis | `qpdac gemini --set qpda` |
| rOpenSci statistical software | `qpdac gemini --set ropensci_stats` |

[Configure Gemini in `config/gemini.yaml`](https://github.com/wolski/qpda-partlist-review/blob/main/config/gemini.yaml). With `model: ask`, QPDAC lists the models on your account when you start a round. Replace `ask` with a model ID from `agy models` to skip the question. The `--model` option overrides the file for a new round. Set `timeout_min` to the number of minutes allowed for each review. The default is 45.

Add `--dry-run` to check the model, timeout and selected reviews without downloading tools or calling Gemini. Repeat the command after a quota reset to resume. QPDAC keeps the round’s saved model and skips completed reports after checking their prompts and source versions. To switch models, start a new round with `--out` and a new folder.

Share the `gemini-<set>.zip` file beside the checkout, for example `gemini-ropensci_stats.zip`. It contains each validated `report.md`, `prompt.md` and `run.json`. Sessions and logs stay local. Antigravity omits the prompt text from its stream, so the prompt check compares `prompt.md` with the argument QPDAC recorded when launching `agy`.

For **adversary checks**, add `harness: gemini` and its `model` ID as one entry under `models` in [the review grid](https://github.com/wolski/qpda-partlist-review/blob/main/config/review-grid.yaml) before starting a new round. Run `qpdac grid adversary`. Gemini checks the preceding model’s reports and the next model checks Gemini’s reports.

## Running in Docker

Keep only the two model server URLs in `../endpoints.json`, beside the checkout. Replace these examples with the internal base URLs. Set `QPDAC_ENDPOINTS` to use a different file.

```json
{
  "qwen": "http://qwen.example.org:8000/v1",
  "deepseek": "http://deepseek.example.org:8000/v1"
}
```

From the checkout root, pull the release and preview the same round as the workstation.

```bash
git pull --ff-only
./bin/qpdacdock update
source ./setup.sh
```

**`qpdacdock update`** checks that Pi loads both models with a 65,536-token output limit before switching to the new GitHub image. Docker mounts the URL file read-only. The image writes Pi’s settings in memory for the life of the container.

**`source ./setup.sh`** adds the launcher to this shell and previews the selected round. For independent rounds, link `output` to the parent directory of the sets before sourcing the script. The launcher mounts that directory. For older checkouts without `output`, a name selects or creates `../rounds/<name>`. Only switch rounds while the grid is idle.

**`qpdacdock grid all`** starts Qwen and DeepSeek. If one job fails, independent reviews continue and the command reports failure at the end. Check the job logs and rerun the command to resume. Codex and Claude Code use the workstation logins.

The checkout supplies the standards and prompts. Setup uses `../home` for the runtime cache and `../site` for the site. Keep the checkout, rounds, cache and URL file on a disk Docker can read.

For a split round, use `HARNESSES='[codex, claude-code]' qpdac grid adversary` on the workstation. Once both machines are idle, use `make sync-round` with the selected set ID, for example `make sync-round SET=ropensci_stats`. Set `QPDA_SYNC_TARGET` to the remote parent directory of the sets. The command appends the chosen set ID. Sync compares the two manifests before copying evidence, merges compatible pins and leaves existing evidence in place. A conflict stops the transfer. Check the two round selections and resolve the conflicting assignments or pins before retrying. Repeat the grids to check reports received from the other machine.

## How one report reaches the site

Does DAPAR + ProStaR keep the original intensities after normalisation? Standard **QP3.0** asks this in the **data preparation** run (sections QP1–QP4).

1. **Prepare the prompt.** `qpdac run` checks out both repositories from the [tool entry](tool-entry.md) in `clones/dapar/DAPAR/` and `clones/dapar/Prostar/`. It combines the instructions, required IDs, standards and report template. The optional preview writes `build/prompts/dapar/data_preparation.md`.
2. **Review the code.** Each model answers Y, N or NA for QP3.0. QPDAC verifies the prompt and checks the report for missing answers and mismatched source commits.
3. **Check the evidence.** As soon as Qwen’s report and session are ready, DeepSeek can verify Qwen’s answer against the code. This *adversary review* can start while other models are still writing.
4. **Score the chapter.** `qpdac build-site` calculates **Y / (Y + N + NA)** from the original verdicts in included sections. The site shows disputes separately. Features are unscored. `qpdac export` writes the comparison to `build/data/qpdac.json`.

`config/review-grid.yaml` pairs each reviewer with the model that checks its report.

| Primary reviewer | Adversary reviewer |
| --- | --- |
| Qwen4-35B-A3B-FP8 | DeepSeek-V4-Flash-DSpark |
| DeepSeek-V4-Flash-DSpark | gpt-6.2-sol |
| gpt-6.2-sol | claude-opus-5-5 |
| claude-opus-5-5 | Qwen4-35B-A3B-FP8 |

## Review rounds

For independent rounds, create a parent directory outside Git and link it once from the checkout. Each comparison has its own task templates under `prompts/<set>/`. Each `output/<set>/` contains its own `reviews/round.json`, reports, recorded prompts, logs, generated prompt previews, workflow state and site. To start another round for one set, retain its former folder under an archive name and prepare a fresh folder for that set.

```sh
mkdir -p "$HOME/qpdac-rounds/by-set"
ln -s "$HOME/qpdac-rounds/by-set" output
qpdac prepare-round --set qpda
qpdac prepare-round --set data_import
qpdac prepare-round --set ropensci_stats
qpdac prompts --set all
qpdac build-site
```

Use `qpdac build-site --set data_import` to refresh the importer results and keep the last published proteomics round. The viewer reads `sets/<set>/data/qpdac.json` and the report links point to the matching set. Without an `output` directory, the older single-round layout uses the `reviews` link selected by `make round ROUND=/path/to/round`.

Run `qpdac prepare-round` to record the full roster and resolved commits in `reviews/round.json`. For a smaller primary roster, pass the desired reviewer folder labels at creation, for example `qpdac prepare-round codex-gpt-6-2-sol`. The configured rotation still identifies the checker. Without preparation the first executed job records the configured roster and workers append their pins as needed. Rerunning preparation after adding tools appends the new pins. Local harness and tool filters leave coverage targets unchanged.

For a round that predates the manifest, confirm the intended reviewer labels and check tagged versions against trusted checkouts before running `qpdac prepare-round`. Synchronise the manifest with the reports. A receiving host needs no checkouts to validate them. Each scored report must have matching component pins, complete answers, matching runner metadata and a saved prompt that agrees with both the applicable template and the session’s first message. For the three known proteomics revisions before the ID checklist, the validator renders the original task from `prompts/qpda/pre-checklist/` with the same standards and pinned sources. The Overview lists the reasons for excluded records.

The grid leaves occupied review folders alone, including incomplete or obsolete evidence. Check the reported reason and preserve the original round before replacing work. A missing or invalid adversary check leaves the original score intact.

| What changed? | What to rerun |
| --- | --- |
| Guide text in `docs/` | `qpdac build-site` reuses the saved reviews. |
| Review instructions, standards or report template | Select a new, empty round. Preview it, then run `qpdac grid all` to repeat reviews and checks. |
| Only the adversary instructions | Copy the original runs into a new round without their `adversary/` folders. Run `qpdac grid all` to regenerate the checks and site. |

## Publish MethodMark

A review run writes private evidence. A viewer release changes the web interface and the portable viewer. A result release changes the data, guides, evidence and downloads for one comparison. Each operation is explicit.

### Migrate the existing site once

Use a filesystem that supports relative symlinks, hard links, advisory locks and atomic rename. Set `SITE` to a new, dedicated directory path and `LEGACY` to the existing public site. Both publishers need access to the new destination. Use a separate installation of the release CLI so that installing a viewer cannot change the runner checkout or environment.

1. Freeze publication to the old destination. Compare each public download index with the runner's release ledger and verify ZIP checksums. Resolve discrepancies against the published files. Keep private preview archives separate.
2. Run `qpdac seed-results "$SITE" "$LEGACY"`. This reads the old public files, verifies the archives against their JSON and checks for missing report pages. It requires a fresh destination and prints the first catalog generation. Leave the original directory intact.
3. Install the first verified viewer using `none` as its base. Test a read-only mount at the existing URL prefix. Verify the old download URLs and checksums, evidence pages, bookmarks, guides and offline viewer.
4. Point the static server's read-only mount at the new directory once. To undo migration, switch the mount back before accepting new publications. Retire old whole-site sync jobs. Keep the mount fixed for subsequent releases.

### Release or roll back the viewer

Use a successful GitHub CI run on the approved full commit on `main`. Set `RUN` to the run ID, `COMMIT` to the full commit and `DIGEST` to the SHA-256 of the inner ZIP printed in the run summary. Obtain the digest independently of the download. Use an empty download directory. Run these commands from the release environment, including when a review is active.

```sh
gh run view "$RUN" --repo wolski/qpda-partlist-review --json headBranch,headSha,conclusion
gh run download "$RUN" --repo wolski/qpda-partlist-review --name "methodmark-$COMMIT" --dir "$DOWNLOAD"
BASE=$(readlink "$SITE/ui/current")
qpdac install-viewer "$SITE" "$DOWNLOAD/methodmark.zip" --commit "$COMMIT" --sha256 "$DIGEST" --base "$BASE"
```

For the first install set `BASE=none` in place of the `readlink` command. Check that the viewer revision matches the requested commit and the catalog generation stayed unchanged. Retain approved artifacts and digests for rollback. Reinstall an earlier artifact with the current commit as its base. Older hashed assets remain available for open tabs.

### Publish or restore one comparison

Use the verified runner checkout with the docs dependency group and the selected set's saved evidence. Record the current generation before publishing. The publisher freezes the inputs and rebuilds the export and guides without starting any model jobs. It takes existing release numbers and ZIPs from the public comparison.

```sh
BASE=$(readlink "$SITE/sets/current")
qpdac publish-result "$SITE" --set data_import --base "$BASE"
```

To restore that comparison, set `PREVIOUS` to the recorded generation. A restore creates a new catalog and retains later numbered downloads. Other comparisons continue to use their existing files.

```sh
BASE=$(readlink "$SITE/sets/current")
qpdac publish-result "$SITE" --set data_import --base "$BASE" --restore "$PREVIOUS"
```

Both publishers lock the final switch and check the installed counterpart. A stale base means another publication won. Inspect the active versions before rebuilding. For a format change, first release a viewer supporting both formats. Keep previous result generations available for rollback and for tabs that already loaded the catalog.
