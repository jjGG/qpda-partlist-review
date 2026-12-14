# Plan for multiple comparison sets in QPDAC

**Review a pinned tool once per run and model within a round. Reuse eligible reports across comparison sets.** QPDAC keeps set membership, reference roles and score exclusions out of prompts. Reviewers see the unmodified source, which can include peer-review badges. These are independent assessments using the same standards.

## First two sets

| Set | Question | Members | Chapters |
| --- | --- | --- | --- |
| `qpda` (default) | How do proteomics downstream analysis tools compare? | The eight current tools, including ProteoBridge | All six current chapters, subject to each tool's scope |
| `data_import` | How does APB2 compare with peer-reviewed scientific data importers? | APB2, ProteoBridge, lightr, treeio, plater | General and Software Packaging and Usability (SP) |

The second set has two distinct subjects. [ProteoBridge](../tools/proteobridge.yaml) covers APB2, APB FASTA and APB Catalog. A new `apb2` entry covers only the package intended for pyOpenSci submission, at the same APB2 commit as the suite. The two entries need independent reports because their documentation, public interfaces and installation requirements differ.

Use three rOpenSci references for complementary reasons. [lightr](https://github.com/ropensci/software-review/issues/267) imports multiple vendors' formats and metadata, [treeio](https://github.com/ropensci/software-review/issues/179) converts between scientific formats while carrying annotations, and [plater](https://github.com/ropensci/software-review/issues/60) reshapes experimental tables. Pin one stable release of each to its resolved commit and record the review link. The link establishes project review history. QPDAC scores the selected commit independently.

## One registry and explicit membership

Keep the existing [tool entries](../tools/) as the authority for repositories, pins, components, applicable chapters and excluded sections. Add three tables alongside the [existing tables](../config/schema.sql), using their SQLite validation and ordering conventions.

| Proposed table | Columns | Rule |
| --- | --- | --- |
| `config/sets.tsv` | `id, title, question, is_default` | One row per set, exactly one default |
| `config/set_tools.tsv` | `set_id, tool, role, review_url` | Unique pair. A member can serve as a reference in one set and a regular member in another |
| `config/set_chapters.tsv` | `set_id, chapter` | Unique pair. List chapters explicitly so a new chapter never changes existing comparisons silently |

Use `member` and `reference` as the two roles. Record the review links on the three rOpenSci memberships. Keep roles out of the scoring formula. A third comparison of registered tools should require only table rows.

For example, `proteobridge` has two membership rows and one tool entry. The `apb2` entry has one membership in `data_import`. Sharing a repository does not imply sharing a review.

Validate set and chapter IDs in SQLite. After loading the registry, reject unknown or archived members, empty sets, active tools without membership, and members with no applicable chapter in their set. Reserve `all` for scheduling. A tool leaves one set by removing its membership. Archive it when it leaves its last set, preserving earlier rounds.

## Resolve scope once

For each member, intersect the set's chapters with the tool's chapters. Select every run of the resulting chapters in [run order](../config/runs.tsv). Component restrictions still apply per run. Keep excluded sections in the prompt and omit their verdicts from scoring as today.

Resolve these pairs in one Python function shared by prompt previews, grid targets, profile selection and export. The viewer reads the resolved scope. Apply [grid](../config/review-grid.yaml) tool filters and machine-specific harness selections only when scheduling work. They leave published membership and expected review counts unchanged.

| ProteoBridge in a complete review by one model | Runs | Standards counted |
| --- | ---: | ---: |
| `qpda` | 6 | 68 General + 21 SP + 9 QP = 98 |
| `data_import` | 3 | 68 General + 21 SP = 89 |

The suite shares `general_docs_tests`, `general_code` and `sp` between sets. Its three QP runs remain exclusive to `qpda`. The same model must give the suite identical General and SP scores in both views. Overall can differ.

## Select jobs

Keep the current round layout `reviews/<tool>/<run>/<harness-model>/`, with the adversary check beneath the primary report. Set membership never changes a prompt or a report path. Deduplicate the selected tool and run pairs before expanding models and adversary checks. Profile each tool once.

The proposed commands select the stage and set independently.

```sh
qpdac grid review --dry-run
qpdac grid review --set data_import --dry-run
qpdac grid all --set all --dry-run
```

Omitting `--set` selects the default comparison. Apply the same selection to bulk cloning and prompt generation. Leave the single-tool run command unchanged. Whenever the site stage is requested, finish the selected jobs and [rebuild the shared site](#build-the-shared-site) across all sets.

**Expected workload per model from an empty round** — 66 existing tool and run pairs, 15 in the importer set, three shared, 78 distinct. The new set adds 12 primary reviews per model and their corresponding checks. These counts describe targets before checking saved work.

After a membership or chapter edit, compare the union of required tool and run pairs before and after the edit. Preview newly required jobs, reuse matching evidence and retain reports for removed pairs in the round. Adding ProteoBridge to `data_import` adds zero suite runs. An importer whose entry includes General, SP and QP gains three QP runs per model when it moves from `data_import` alone to both sets.

Apply [one eligibility check](#validate-saved-reviews) to every required review before scheduling adversaries, computing scores, counting completed work or comparing references. Rebuilding alone suffices when every required review and check already matches.

## Score and display each set

Keep [QPDAC's scoring rules](../docs/decisions.md#scoring). Compute Overall in Python from eligible verdicts for the set and tool using **Y / (Y + N + NA)**. Missing and stale reports add no votes. Display [review coverage](#measure-review-coverage) beside Overall and each chapter score.

Lead the importer view with SP and its coverage. The saved ProteoBridge General review has 16 NA verdicts out of 68. General alone supplies 68 of 89 verdicts while leaving all 21 packaging standards unchecked. Show SP as missing until its review arrives.

When a set contains references, let the reader select a member and one model. Flag a potential improvement when the member receives N and **every designated reference receives Y on the same standard from that model**. If the member or a reference has a stale, missing, excluded or NA verdict for that standard, omit the flag. Show the evidence and any eligible adversary dispute.

For APB2 this compares its verdicts with the three rOpenSci packages. The suite remains visible as a separate member. The resulting list helps the author prioritise work and carries no pyOpenSci acceptance threshold.

Publish one export and one site. Advance the [export schema](../schema/qpdac.schema.json) and viewer together from format 9 to 10. Store tools and reports once. Export the resolved membership and chapters, expected and observed reviewers, coverage and reasons for ineligible reports. Add the set ID to each score's existing keys.

Add a set selector and shareable links such as `#/overview?set=data_import`. Existing links open the default set. Carry the selection through Overview, Comparison, Reviews, Disagreements, Prompts, Tools and Repositories. Scope counts, model choices, chapters and feature rows consistently. Keep the complete configuration accessible in Tables. Report links continue to point to the same evidence.

## Validate saved reviews

Create a round manifest at `reviews/round.json`. Record the intended primary reviewers and adversary assignments before applying local filters, including the harness, full model ID and configured effort. For each tool and run, record its selected components, repository URLs, requested versions and full resolved commits. Resolve each tag once and reuse its commit across runs. Append pins for newly required pairs without changing existing pins.

Synchronise the manifest with the evidence. The [current sync](../Makefile#L94) skips existing files, so compare manifests explicitly, merge compatible additions and report conflicts before combining reviews. Preserve the originals on conflict.

1. Check the intended tool entry and run against the manifest. Reconstruct the expected prompt from the recorded pins, current templates, rules, standards and feature rows. Separate rendering from [local clone lookup](../src/qpda_partlist_review/prompts.py#L134) so validation works offline on a receiving host.
2. Check the report's tool, run, components and [completeness](../src/qpda_partlist_review/reports.py#L440). Match the harness, full model ID and configured effort against the run record. Compare the saved prompt with the expected text and [the session's first message](../src/qpda_partlist_review/check.py#L63).
3. Accept an adversary check only when it addresses that eligible primary report and matches the intended adversary, prompt and evidence. A missing or obsolete check leaves the eligible primary score intact.

| Result | Action |
| --- | --- |
| Eligible | Reuse once in each applicable set |
| Missing, with no saved work | Offer the job in the selected grid |
| Stale, incomplete or conflicting evidence | Preserve the files, show the reason, exclude the affected result and block dependent checks. Follow the [round policy](../docs/running.md#review-rounds) before replacing evidence |

For an existing round, record the intended reviewer list explicitly and verify resolved commits against the pinned tool entries and trusted checkouts before importing reports. Keep unverifiable evidence visible with its reason. The current baseline has 58 primary reports from `codex-gpt-6-2-sol`. All 58 matched the configured reviewer, component pins, expected prompts and first messages and passed completeness checks.

## Measure review coverage

Show **eligible primary reports / expected primary reports**. The expected count is the number of distinct tool and run pairs in the set multiplied by the number of intended reviewers. A single-model view uses one reviewer. A tool or chapter view restricts the required pairs accordingly. Count adversary checks separately.

Use the full configured reviewer list for new rounds unless the maintainer explicitly selects a smaller roster at creation. Record that choice once. Local filters, `default_primary` and the set of models with reports on disk cannot change it.

| Intended reviewers for the current `qpda` set | Expected primary reports |
| --- | ---: |
| One selected model | 66 |
| Three default primary reviewers | 198 |
| All four configured reviewers | 264 |

## Build the shared site

Run only the selected review, adversary and profile jobs. Then rebuild the site unconditionally whenever the site stage is requested, including when no selected job ran. Read eligible evidence from every set, including newly synchronised reports, and remove results whose evidence disappeared.

Keep unselected jobs out of the [site rule's prerequisites](../workflow.smk#L114). Use the same eligibility decisions for the export, report pages and snapshot. Include set definitions, the manifest and preserved evidence in the snapshot so a reader can distinguish scored reports from historical ones.

## Implementation order and acceptance checks

### 1. Migrate the existing comparison

Start with `qpda` alone. Introduce the tables, scope resolution, round manifest, eligibility check and shared build. Reproduce the eight tools, 66 tool and run pairs, 58 saved primary reports, scores, prompts and report links. Include both regressions from the [design review](REVIEW_comparison_sets.md) in this milestone.

- **Stale report** — On a host without clones, accept a synced ProteoBridge General code report with 13 Y out of 33. Change only the APB2 pin in a fixture. The old report now contributes zero votes, counts as incomplete and triggers no adversary job. Preserve it with the reason. Repeat with a changed prompt and reviewer identity.
- **Shared site** — Restrict jobs to mSMU and sync a ProteoBridge report. Request the site stage with no pending mSMU work. The report appears. Remove it and rebuild. The result disappears. Neither build launches a ProteoBridge job.

### 2. Exercise overlap with fixtures

Add a second set sharing one tool. Verify all three grid selections, invalid memberships, split-host sync and conflicting pins. A shared review counts once per applicable set. Invalidating it removes its votes from both. Changing a role or membership leaves the prompt byte-identical.

Update the [discovery test](../tests/test_workflow.py#L45) for explicit membership. Check both the zero-run and three-run membership changes, removal from one set and archiving after the last membership ends.

### 3. Connect export and viewer

Verify the two Overall denominators of 98 and 89, identical shared chapter scores, stable coverage across host filters and missing SP results. Test reference flags, set switching, direct links and snapshot contents. Run `make check`.

### 4. Add the importer set

Register APB2 and the three pinned references. Verify that the standalone APB2 commit matches the suite's, the registry has 12 tools across 13 memberships and the union has 78 distinct tool and run pairs. Confirm no QP runs in the importer set and unchanged default results. Preview the grid and run `make check` before launching reviews.
