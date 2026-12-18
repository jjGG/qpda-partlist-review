# Changelog

## 0.1.0

- Open downloaded ZIPs on the same MethodMark Home as the website. Each comparison has one card for its newest loaded release. Older versions remain available under **Local releases**.

- Feature scans, chapter reviews and adversary checks now ask the agent to run `qpdac check-draft` and repair its report before submitting. The offline check reports bad citations against the local sources and checks the required rows for that run.

- Release the MethodMark viewer and individual comparison results independently. Home loads a small catalog and each comparison opens its own export. Replace the whole-site deploy command with verified, reversible activations.

- MethodMark opens on Home with links to QPDAC, Scientific data import and rOpenSci statistical software. Tabs switch comparisons while keeping the current view. The viewer footer links to rOpenSci and pyOpenSci.

- Accept titles, notes and escaped table pipes in feature reports while checking every feature ID and evidence link.

- Seed feature scans with 16 scientific data import capabilities and 27 statistical software capabilities. Both sets reuse applicable proteomics feature IDs and include capabilities documented by the other tools in the comparison.

- `qpdac grid features --set ropensci_stats` scans one tool per model, even with no predefined rows. The Features tab and data releases include public interfaces, findings and proposals. Standards reviews now focus on verdicts. Previous reviews retain their feature evidence.

- `qpdac grid review --set ropensci_stats --dry-run` previews 97 reviews per model. General and Software packaging and usability cover all 27 packages. Regression, exploratory data analysis and unsupervised learning cover the packages in each category.

- Shared reviews can be included without private sessions. QPDAC checks the submitted files against their import checksums, the pinned prompt and the tool versions. Downloads links supplementary reports separately from the scored reviews.

- Download the standalone viewer or run `qpdac view` with one or more data ZIPs. Both open the original format 1 comparison and the current format 10 releases. Downloads lists the tools with reports in each archive.

- Downloads groups numbered releases by comparison set on one page. ZIP and JSON filenames include the set name, release number and UTC timestamp. Viewer updates preserve existing downloads.

- Gemini uses the shared runner and Snakemake workflow for primary and adversary reviews. The `qpdac gemini` shortcut runs only primary reviews. Use a fresh `--out` folder for rounds started with the old standalone command.

- Set the Gemini model and timeout per review in [config/gemini.yaml](config/gemini.yaml). Preview both with `qpdac gemini --dry-run`.

- `qpdac gemini --set data_import` and `qpdac gemini --set qpda` run a resumable primary review round through Google Antigravity CLI. The results ZIP includes validated reports, prompts and model details. Session logs stay local.

- One site now serves both comparison sets. The selector and shareable links preserve the current view. Export format 10 includes set membership, scores, review coverage, expected reviewers and reasons for omitted evidence.
- `qpdac grid`, `clone` and `prompts` accept `--set data_import` or `--set all`. The default remains `qpda`. Shared reviews use a single round manifest and are validated against the original pins and prompts before reuse.

- The Docker image sets and verifies a 65,536-token output limit for Qwen and DeepSeek. Keep just their server URLs in `../endpoints.json` outside the checkout.
- `qpdac grid` continues independent jobs after a failure and returns a failing status at the end.
- Every active tool gets one Software Packaging and Usability run per model. Its [seven sections and 21 standards](config/standards/sp.md) draw on pyOpenSci's review guide and apply across languages.
- Split grids now wait for a synced report, session and prompt before checking it. Snakemake can only start models selected by `HARNESSES`, even when a check depends on another machine’s review.
- `source ./setup.sh [round-name]` prepares a fresh review shell, checks for the local pi configuration and previews the selected round without starting reviews.
- The checkout includes `bin/qpdacdock` so Docker hosts can update the image and preview reviews without installing Python or uv.
- `qpdacdock update` and `make image` install the latest GitHub image on this machine and keep the existing image if the download or runtime checks fail. All `qpdacdock` commands require a local Docker socket.
- `qpdacdock grid all` runs the review host’s grid in Docker. It shares the selected round and keeps the Linux environment separate from the host’s Python environment.
- The guides now link directly to each task, show a complete AlphaPeptTools configuration and explain overall scores, review status and PSI term requests. The README uses the full QPDAC workflow for review rounds.
- The repository follows the FGCZ Python Project Reference: `uv.lock` is committed and every hook and CI step runs `--frozen`; Ruff checks the reference's rules (docstrings, security, pylint, pathlib and more); every source module has its own test module; tests cover 100% of lines and branches, with changed-line coverage, a package smoke test, a docs-link check and a strict documentation build in the pre-push stage. CI runs both hook stages, the tests on Python 3.12 with the lowest and on 3.14 with the highest dependency versions, and a weekly dependency audit. `make check` runs the two hook stages
- `runner.run` (and `api.run`) takes a `RunRequest` with the tool, run, harness, model and run options instead of sixteen parameters
- The Snakemake helpers moved from `workflow_helpers.py` into the package as `qpda_partlist_review.workflow`; `workflow.smk` imports them from there
- Coding agents' instruction files in `docs/` (`AGENTS.md` and its links) are left off the published site
- The console command is `qpdac`. `qpdac --help` and subcommand help use the FGCZ reference CLI format, with typed arguments, choices, and defaults. CLI errors are logged to stderr.
- Reviews judge every standard of a tool's chapters with rOpenSci's nomenclature: chapters (rOpenSci's general, EDA, regression and unsupervised, and QPDA's own `qp`), numbered sections and standards, sub-items included. Each standard gets Y, N or NA, as rOpenSci's srr compliance assessment does, and a chapter's score is Y / (Y + N + NA). The 32 hand-picked rOpenSci standards, the criteria that bundled standards and the parts are gone: the ten parts are the sections QP1 to QP10 of the `qp` chapter, and QPDA's 16 standards are renumbered QP1.0 to QP10.0.
- One review covers a run: a set of sections of one chapter, read together. The general chapter runs in two (documentation and tests; the code), `qp` in three (data preparation, statistical model, use and tracing); every other chapter in one. Reports (schema 2) name their `run`; reports of earlier rounds no longer load.
- Reviewers read our versions of the chapters in `config/standards/`: 65 entries that name an R function, class or tool say what they check instead, each linking to its original in the vendored `standards/`, which now includes the unsupervised chapter. The prompt holds the chapter's intro and the full text of the run's sections, without references. QPDA's standards gain a Typical Y next to their Typical N.
- The verdict is per standard: Y when the documented entry points the standard concerns meet it; code elsewhere that breaks it is a defect, not an N. A defect may name the `standard` it breaks; the export carries it, and the viewer lists such defects under that standard's reasons.
- G1.3, G2.2, G2.4a, G2.4c and G2.15, the general standards the models split on most often, gain Typical Y, Typical N and Typical NA examples.
- The regression chapter is for tools whose API lets the user specify the model, by a formula, a design matrix or a list of covariates; tools with fixed group comparisons only no longer get it.
- Tool entries (schema 2), archived ones included, name their `chapters`; `excluded_sections` replaces `excluded_parts` and only leaves sections out of the scores, while the viewer still shows their verdicts; a component's `sections` replaces `parts`.
- The configuration is a set of tables in `config/`, declared with keys and allowed values in `config/schema.sql`: chapters, sections, standards, runs, run_sections, features and feature_terms. Every load builds an SQLite database from them and names the file and line of a violation; `qpda sync` checks every heading and standard against the chapter documents. The part YAML files and the generated guide pages, including the copies of the rOpenSci chapters, are gone.
- The Comparison shows a chapter by section, with tools as rows. "All sections" gives each tool's score per section, and a section's page has one column per standard, three model letters per cell. A cell opens that tool's reasons, and the features follow in a second table. Export format 8 adds the section scores.
- A Prompts tab shows, per run, the exact prompt each review was sent, with a tool × model grid naming the version of the skill and standards text it got; each report page links its prompt as `prompt.txt`. Export format 9 carries the prompts: each run's distinct texts once, and per review its task and text.
- A Repositories tab after the Overview puts every tool's repository statistics in one table again (first and last commit, commits, contributors, tags, first AI attribution, source lines, CI, coverage), with the tool's citations. prolfqua's profile now measures prolfquabenchmark and prolfquarticle2023.
- Review and adversary prompts list every required standard ID before the full standards text. The list includes the total verdict count and gives each parent and sub-item its own line without links. The prompts use plain Markdown with a `##` heading for each section. Adversary prompts add the reviewed report, prompt check, scope and session digest. Prompts from earlier rounds still export.
- Our versions of the four rOpenSci chapters no longer depend on R or on links: R-specific prose, examples and code are reworded for any language, naming an R function only next to a Python equivalent, and every link is replaced by a short statement of what it pointed to, including rOpenSci's worked demonstrations. The standards themselves are unchanged.
- The review rules put the verdict rules (Y, N, NA, no partial, Typical lines) in their own Verdicts section before the steps. A section the tool does not cover no longer makes all its standards NA at once; each standard gets its own verdict and reason.
- In the Comparison, hovering a standard's or section's heading shows its text from the chapter document; the repeated chapter and section headings and per-table hints are gone, and the score definition joins the legend.
- The viewer reads export format 8, which carries each chapter document. A new Chapters tab renders them, and every standard, section and location link in the viewer opens its line there.
- The viewer reads export format 8: the Overview shows a score per chapter with its Y, N and NA counts, the Comparison one chapter with its standards grouped by section, and a new Disagreements tab the standards on which models disagree or an adversary disputed a verdict. The Tables tab shows each table in its own subtab, with a filter per column, and a standard's code opens its text.
- The README and guides link standards, feature rows and chapters at their only source, the files in `config/`, instead of generated pages.
- Cite the rOpenSci Statistical Software Peer Review book with its authors and Zenodo DOI in the README and in our versions of its chapters.
- Reviews leave git: each review round is a folder outside the repository, named by its start date and linked as `reviews` with `make round`. A new round starts empty. `make sync-round` copies new runs both ways between two machines without overwriting any.
- The grid's `harnesses` setting limits a machine to its own harnesses, e.g. the local models on the review host and Codex and Claude Code on a workstation; `make grid HARNESSES='[pi]'`.
- A Docker image for the review host, with Python, uv, Node and pi: `make image`, `make docker-<target>`, and `make publish-site` to rebuild and copy the site.
- The site serves the review rounds' zips under `rounds/`, linked as Review rounds next to Documentation; `qpda publish` copies them from `build/snapshots/`.
- `qpda snapshot` writes a review round as one zip for Zenodo: the reviews of the compared tools with prompts, run records and sessions, the export `qpdac.json` and a README. It stops when a run lacks its session or a file names a local model host.
- `qpda run` no longer replaces a saved session; `--force` does.
- Every run, not only pi runs, redacts the hosts of the pi providers from its saved report and session; the workflow gives every run the grid's pi agent folder.
- Each review starts from one self-contained prompt, the same for every model reviewing a tool and run: the task, the review skill, the run's block of the runs reference, the chapter intro and the run's sections, and the report template. Reviews record it as `prompt.md`, and the prompt check compares the session with it. Adversary prompts add the report, its prompt check, the scope and a digest of the review session's tool calls.
- `qpda clone` checks out each tool's components once, at their pinned versions; runs get read-only copies in `./src/` and need no network. Agents no longer clone, load skill files or read `./input/`. `qpda prompts` writes every review prompt for reading before a grid.
- Agent sessions (`session.jsonl`) leave the repository, to be archived on Zenodo per review round. Report pages on the site still link each review's session.
- Feature rows move out of the part files into one table, `config/features.tsv`, with a `part` column; their links to PSI terms move to `config/feature_terms.tsv`. The part files keep the criteria.
- Add 36 feature rows merged from the reviews' proposals, e.g. removal of contaminants and decoys, exclusion of shared peptides, median roll-up, directLFQ, multiple imputation, permutation tests and a machine-readable processing record. Three are marked: feature mean or median imputation and imputation within groups (unsafe), and the minimum-intensity threshold (disputed).
- Mark feature rows whose method is disputed or unsafe for the test that follows, e.g. per-group detection filters and constant imputation, with a caution and references; the features guide, the Comparison and the Parts catalog show the mark.
- Retire the group-label criteria of normalisation and summarisation (NRM-UNB-LABELS, SUM-UNB-LABELS) into disputed feature rows. Existing reports keep their verdicts on the two, which no longer count towards any score.
- Publish the pinned copy of the rOpenSci standards that reviewers read as three guide pages, and link every cited standard there, from the criteria guide, the QPDA standards page and the Comparison, instead of the live rOpenSci site.
- Add the QPDA standards page: for each of the 18 criteria without an rOpenSci standard, why it matters, what typically earns a ✗, and references. The criteria guide and the Comparison link each such criterion to it.
- Rename seven more criteria so their titles state what a ✓ asserts, e.g. "Calibrated and reported uncertainty" and "Recorded input provenance".
- Name each group-label criterion by the property a ✓ asserts, e.g. "Filtering without group labels, or with their effect accounted for", so a green mark always means the desirable outcome.
- Comparison lists tools as rows and criteria as columns, with the part's overall share; click a column heading to order the tools by name, overall share or one criterion. Reasons open per criterion below the table.
- The comparison is now a TypeScript viewer at the site root, built like the apb-studio viewers: Overview heatmap with a model filter, Comparison per part with expandable reasons, a sortable Reviews table, Tool configurations with highlighted YAML, and the Parts catalog. Each view and selection has its own address.
- `qpda export` writes the comparison as data, `qpdac.json`, described by `schema/qpdac.schema.json`; the export carries the scores, and the viewer computes none.
- `qpda publish` writes the viewer, the export and the guides into one folder for a plain file server, and `qpda view` serves it; `qpda deploy` copies that folder. Guides and report pages move from the site root to `docs/`.
- Remove `qpda assemble` and the Markdown pages for Overview, Comparison, Tool configurations and Parts catalog. The site no longer serves raw YAML files; the viewer shows them.
- Show the Overview as a heatmap of the share of criteria met, with counts on hover, summary tiles, citation counts per tool, and part headings that link to their Comparison tabs (contributed by Jonas Grossmann).
- Limit the comparison to AlphaPeptTools, DAPAR + ProStaR, DEprot, mSMU, PIMMS, prolfqua + prolfquapp, ProteoBridge and ProteoPy for the first outreach round; DEP, directLFQ, MS-DAP, MSstats, NormalyzerDE, Pirat, PrePAIReD, proBatch, ProteinBatcher and QFeatures move to `tools/archived/`.
- Leave review pages of archived tools off the site.
- Let a tool entry exclude whole parts with `excluded_parts`; Overview and Comparison mark them out of scope, and the review grid skips them.
- The criteria page links each standard code to its definition in the rOpenSci review guide and explains the code prefixes.
- Both review skills use a single Markdown part list generated from the same source as the public tables.
- The website configuration, assembled comparison and HTML build now live under `docs/`.
- The review grid and part-list manifest now live under `config/`, with one YAML file per part.
- Validate component pins and adversary coverage before saving new reports, and show unchecked items in archived reports.
- Display containerised non-interactive workflow execution as one PrePAIReD row.
- Show verdict reasons in a collapsed section within each part tab, with reports and defects in Review details.
- Add a top-level Overview with per-model checkmark counts and an All models tab showing checkmarks out of recorded verdicts.
- Link the FGCZ logo to Bioinformatics Services in the site footer alongside the ETH Zurich, University of Zurich, and SIB logos.
- Add ProteoBridge to the tool configurations with pinned apb2, apb-fasta, and apb-catalog repositories.
- Show per-paper OpenAlex citations on Overview and count CI configuration files in Repository stats.
- Let Qwen and DeepSeek reviews run in parallel with one job per local endpoint.
- Show one tool per row in Overview, ordered by checkmark share across all models and by checkmark count in individual model tabs.
- Add PrePAIReD to the tool configurations.
- Give review runs exact feature labels and adversary runs the exact report identity and check list used by validation.
- Discover new tools automatically and run their missing Qwen, DeepSeek, and Codex reviews by default.
- Show Quantitative Proteomics Downstream Analysis Comparison (QPDAC) in the site header and browser title. Overview opens with the italic QPDAC introduction, and Comparison and Tool configurations open directly with their content.
- Show readable criterion names alongside their review IDs and label links to individual rOpenSci Statistical Software Standards.
- Tighten the spacing below the navigation on Overview, Comparison and Tool configurations.
- Link criteria in both review skills to the exact lines of their bundled rOpenSci standards.
