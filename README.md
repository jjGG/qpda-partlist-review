# MethodMark

MethodMark reviews scientific software against published standards and links verdicts to the reviewed code. [Open MethodMark](https://apps-dev.bfabric.org/qpdac/).

Choose **QPDAC** on **Home** to open the Quantitative Proteomics Downstream Analysis Comparison. It compares tools that turn precursor, peptide or protein quantification tables into processed matrices or differential-expression results. The other two comparisons are [Scientific data import](https://apps-dev.bfabric.org/qpdac/#/overview?set=data_import) and [rOpenSci statistical software](https://apps-dev.bfabric.org/qpdac/#/overview?set=ropensci_stats).

Scientific data import compares standalone APB2 and the ProteoBridge suite with lightr, treeio and plater. Each comparison tab has a shareable address.

**Overview** orders tools by their **Overall** score. It pools the included verdicts across each tool’s chapters. Four Y, one N and one NA give 4/6, displayed as **67%**. Tools can cover different chapters, so check the scope before comparing scores.

## Open downloaded releases

On [Downloads](https://apps-dev.bfabric.org/qpdac/#/downloads), expand **Tools** to see what each release covers. Save one or more data ZIPs in an empty folder. Leave them compressed and keep the filenames. Open a terminal in that folder and choose one method.

### From the viewer ZIP

Save [qpdac-viewer.zip](https://apps-dev.bfabric.org/qpdac/qpdac-viewer.zip) in the same folder. Python 3.9 or later runs the ZIP directly.

```bash
python3 qpdac-viewer.zip *-release-*.zip
```

### From GitHub

Install Git and [uv](https://docs.astral.sh/uv/getting-started/installation/). The repository includes the built viewer. The first run installs the `qpdac` CLI.

```bash
git clone https://github.com/wolski/qpda-partlist-review.git
cd qpda-partlist-review
uv run --frozen --no-dev qpdac view ../*-release-*.zip
```

Open [MethodMark Home](http://127.0.0.1:8102/). Load one ZIP from each comparison to see the same three cards and tabs as the website. Each card opens the newest release you loaded for that comparison. To open a single comparison, replace the wildcard with its ZIP path.

Choose **Local releases** for older versions, including original format 1 archives. Within a comparison, **All reports** includes reports omitted from the scores. The viewer reads data and evidence directly from the ZIPs offline. Press **Ctrl+C** to stop.

## How a review works

1. A [tool entry](docs/tool-entry.md) selects the repositories, versions and chapters. Each [run](config/runs.tsv) covers a group of sections from one chapter.
2. Each model gets the same prompt and reads the same code without executing it. It judges each standard Y, N or NA. The separate [feature scan](docs/running.md#scan-features) inventories capabilities and proposes new rows.
3. A different model can check each report as soon as its session is available. The report links to that check when available.
4. MethodMark calculates **Y / (Y + N + NA)** from the original verdicts. Excluded sections, features, Git statistics and OpenAlex citations do not affect the score.

The reviews assess documented design. Measuring performance against known results requires a separate benchmark. See [Decisions and their reasons](docs/decisions.md) and [Why not a ticked table](docs/negative_example.md).

## rOpenSci statistical software

The `ropensci_stats` set compares [prolfqua](https://github.com/ropensci/software-review/issues/833) on its own with the 26 packages that had both the `stats` and `6/approved` [review labels](https://github.com/ropensci/software-review/issues?q=is%3Aissue%20label%3Astats%20label%3A6%2Fapproved) on 16 December 2026. The [roster](config/set_tools.tsv) links to each review. The [tool entries](tools/) pin the code used for this comparison, which may have changed since approval.

| Chapter | Packages reviewed |
| --- | --- |
| General | All 27 packages |
| Software packaging and usability | All 27 packages |
| Regression | prolfqua, dynamite, galamm, GLMMcosinor, hdcuremodels, melt |
| Exploratory data analysis | prolfqua, concstats, gigs, partialling.out, predictNMB, priorsense, stochLAB |
| Unsupervised learning | canaper, dfms, QuadratiK |

Use General and Software packaging and usability to compare the whole group. Overall scores include different chapters. [Preview the review grid](docs/running.md#choose-a-comparison-set) before running it.

## Tools in scope for proteomics downstream analysis

- Open source under an OSI licence, with source and tests public
- Bottom-up mass spectrometry, label-free or isobaric, DDA or DIA
- A version a review can pin: a git tag or commit; no CRAN, Bioconductor or PyPI release needed
- Any language and interface

Out of scope: search engines, quantification from raw spectra or chromatograms, closed-source tools and affinity proteomics.

## Configuration

Each tool has one [tool entry](docs/tool-entry.md): repositories, pinned versions, papers.

- Proteomics downstream analysis ([tools/](tools/)): [AlphaPeptTools](tools/alphapepttools.yaml), [DAPAR + ProStaR](tools/dapar.yaml), [DEprot](tools/deprot.yaml), [mSMU](tools/msmu.yaml), [PIMMS](tools/pimms.yaml), [prolfqua + prolfquapp](tools/prolfqua.yaml), [ProteoBridge](tools/proteobridge.yaml), [ProteoPy](tools/proteopy.yaml)
- Scientific data import includes [APB2](tools/apb2.yaml), [ProteoBridge](tools/proteobridge.yaml), [lightr](tools/lightr.yaml), [treeio](tools/treeio.yaml) and [plater](tools/plater.yaml).
- Reviewed, outside the current grid ([tools/archived/](tools/archived/)): [AlphaPeptStats](tools/archived/alphapeptstats.yaml), [DEP](tools/archived/dep.yaml), [directLFQ](tools/archived/directlfq.yaml), [MS-DAP](tools/archived/msdap.yaml), [MSstats + MSstatsTMT](tools/archived/msstats.yaml), [NormalyzerDE](tools/archived/normalyzerde.yaml), [Pirat](tools/archived/pirat.yaml), [PrePAIReD](tools/archived/prepaired.yaml), [proBatch](tools/archived/probatch.yaml), [ProteinBatcher](tools/archived/proteinbatcher.yaml), [QFeatures](tools/archived/qfeatures.yaml)

Each active tool needs at least one membership. Archive its entry when the last membership ends. Prior reports stay in the review round.

| File | What it sets |
| --- | --- |
| [config/sets.tsv](config/sets.tsv), [set_tools.tsv](config/set_tools.tsv), [set_chapters.tsv](config/set_chapters.tsv) | Comparison questions, default set, tool membership, reference reviews and ordered chapters |
| [config/gemini.yaml](config/gemini.yaml) | Model and timeout for [a Gemini-only run of the review grid](docs/running.md#run-a-comparison-with-gemini) |
| [config/review-grid.yaml](config/review-grid.yaml) | Reviewing models and the order of the adversary ring, tools to review, timeout |
| [config/schema.sql](config/schema.sql) | Declares every table below: columns, primary and foreign keys, allowed values |
| [config/standards/](config/standards/) | Four rOpenSci chapters adapted for any language and QPDA's own chapters on [quantitative proteomics downstream analysis](config/standards/qp.md) and [software packaging and usability](config/standards/sp.md) |
| [config/chapters.tsv](config/chapters.tsv), [config/sections.tsv](config/sections.tsv) | The chapters and their numbered sections, with the line of each heading |
| [config/standards.tsv](config/standards.tsv) | Every standard: its section, label and the line of its entry |
| [config/runs.tsv](config/runs.tsv), [config/run_sections.tsv](config/run_sections.tsv) | The runs: which sections of a chapter one review covers |
| [config/features.tsv](config/features.tsv) | Shared feature IDs. [config/set_features.tsv](config/set_features.tsv) selects rows per set and tool. [config/feature_terms.tsv](config/feature_terms.tsv) links them to PSI terms |
| [config/sources.yaml](config/sources.yaml) | Pinned rOpenSci standards source, vendored verbatim in [standards/](standards/), and the PSI vocabulary |
| [prompts/qpda/](prompts/qpda/), [prompts/data_import/](prompts/data_import/) | Task templates of the two prompts |
| [skills/qpda-review/](skills/qpda-review/SKILL.md), [skills/qpda-adversary-review/](skills/qpda-adversary-review/SKILL.md) | Instructions inlined into every prompt |
| [workflow.smk](workflow.smk) | Schedules reviews and adversary reviews |

Every load builds an SQLite database from [config/schema.sql](config/schema.sql) and the tables, so each key and allowed value is checked; the viewer shows the tables under **Tables**. `qpdac sync` checks every heading and standard against the chapter documents and renders the skill references; the tests fail on drift.

## Run a review round

From the repository root, choose a folder outside the checkout. Reuse the folder to resume a round or choose an empty one to repeat all reviews.

```bash
uv sync --frozen --group workflow --group docs
source .venv/bin/activate
mkdir -p "$HOME/qpdac-rounds/by-set"
ln -s "$HOME/qpdac-rounds/by-set" output
qpdac prepare-round --set qpda
qpdac prepare-round --set data_import
qpdac grid all --dry-run
qpdac grid review --set data_import --dry-run
qpdac grid all --set all --dry-run
```

The preview lists pending jobs without starting any models. After checking the list, run the full workflow once.

```bash
qpdac grid all
```

Each set keeps its own manifest, reviews, generated prompts, logs and published results under `output/<set>/`. Snakemake runs missing reviews and checks, updates tool profiles and builds the local site in `build/site/`. Use `qpdac build-site --set data_import` to update one set while serving the others. Each adversary check can start when its own report and session are ready, while other reviews continue.

- `qpdac view` serves the local site at `localhost:8102`.
- `qpdac snapshot --set qpda` saves a version without rebuilding the site.
- [Publish MethodMark](docs/running.md#publish-methodmark) with `qpdac install-viewer` for the UI or `qpdac publish-result` for one comparison. Either release can be rolled back independently.

**Downloads** groups releases by comparison set. The selected set appears first. Each set starts at Release 1. The ZIP contains the prompts, reports, adversary checks, run records, sessions and comparison JSON. You can also download the JSON alone.

`qpdac build-site` saves each changed comparison locally in `output/versions/<set>/`. Keep this folder, including `releases.txt`, when switching rounds. Each new archive gets the next release number. Adding an older archive leaves existing numbers unchanged. Use `qpdac build-site --viewer-only` to preview the viewer against saved comparisons. Only the public catalog determines public numbering.

See [Running reviews](docs/running.md) for the workflow diagram, model pairings and what to rerun after editing Markdown.

### Run the grid in Docker

[GitHub Actions](https://github.com/wolski/qpda-partlist-review/actions/workflows/docker.yml) builds the runtime for ARM64 and AMD64 when the Dockerfile, model settings or Docker workflow change on `main`. It tests both images before publishing `ghcr.io/wolski/qpda-partlist-review:latest`.

Install the image once with `./bin/qpdacdock update`. From the checkout root in each new Bash or tmux shell, link `output` to the parent of the two local set folders and preview the jobs.

```bash
source ./setup.sh
```

`qpdacdock grid all` forwards `grid all` to `qpdac` inside `qpdac:current`. The supplied image runs the `pi` jobs for Qwen and DeepSeek. See [Running in Docker](docs/running.md#running-in-docker) for the workstation jobs and round sync.

Run `source ./setup.sh` without a name to reuse the selected round. The only host configuration is `../endpoints.json`, with the two private server URLs. The image supplies the model IDs and a 65,536-token output limit for each model.


## Contribute a review

1. Add or update `tools/<tool>.yaml` ([tool entry](docs/tool-entry.md))
2. Run every run of its chapters with `qpdac run` ([docs/running.md](docs/running.md))
3. Run `qpdac grid features` separately. Add approved proposals to [config/features.tsv](config/features.tsv) and [config/set_features.tsv](config/set_features.tsv) before opening a pull request.
4. Before merging, two people from outside the tool's team each add an adversary review

### Compare proposed features

With all three comparison sets built locally and their reports available, run `uv run --frozen python scripts/feature_consolidation/consolidate.py` from the repository root. Open `build/feature-draft.html` to compare the proposals and their evidence. The [prototype](scripts/feature_consolidation/consolidate.py) groups matching labels and applies [suggested aliases](scripts/feature_consolidation/aliases.json). Review each group before changing the catalogue. The draft contains local file links and stays outside the published site.

## Licences

- Skills, prompt templates and the Python package: [MIT](LICENSE)
- Documentation and reports: [CC BY 4.0](LICENSE-docs)
- The text in `standards/`, and our versions of it in `config/standards/`: Mark Padgham, Noam Ross et al., rOpenSci Statistical Software Peer Review, v0.3 (commit 13acd72), [doi:10.5281/zenodo.5556755](https://doi.org/10.5281/zenodo.5556755), [CC0-1.0](https://github.com/ropensci/statistical-software-review-book)

## Development

```bash
make sync
uv run --frozen pre-commit install --install-hooks
uv run --frozen pre-commit run --hook-stage pre-commit --all-files   # fast checks
uv run --frozen pre-commit run --hook-stage pre-push --all-files     # full gate, as `make check`
```

The project follows the [FGCZ Python Project Reference](https://github.com/fgcz/fgcz_python_project_template): uv with the committed `uv.lock`, Ruff with the reference's rules, strict Pyright, deptry, tests mirroring the sources, 100% line and branch coverage, changed-line coverage, a package smoke test and a strict documentation build. `.pre-commit-config.yaml` holds every check; CI runs the same two hook stages, plus the tests on Python 3.12 with the lowest dependency versions and on 3.14 with the highest, and a weekly dependency audit. The `qpdac` CLI uses Cyclopts for commands and Loguru for diagnostics. Contributing: [CONTRIBUTING.md](CONTRIBUTING.md).
