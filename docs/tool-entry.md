# Tool entry

A tool entry tells QPDAC which code to review and which standards apply. Save it as `tools/<tool>.yaml`. The filename must match the `tool` ID.

## Which code does a reviewer see?

AlphaPeptTools uses AlphaBase to read input files. Reviewers need both repositories for **data preparation**, but only AlphaPeptTools for the other runs. This is the entry in [tools/alphapepttools.yaml](https://github.com/wolski/qpda-partlist-review/blob/main/tools/alphapepttools.yaml).

```yaml
schema: 2
tool: alphapepttools
title: AlphaPeptTools
chapters: [general, eda, regression, unsupervised, qp, sp]
excluded_sections: [QP4, QP10]
components:
  - name: alphapepttools
    repository: https://github.com/MannLabs/alphapepttools
    version: v0.5.1
    licence: Apache-2.0
    language: Python
  - name: alphabase
    repository: https://github.com/MannLabs/alphabase
    version: v1.8.1
    licence: Apache-2.0
    language: Python
    sections: [QP1]
papers:
  - doi: 10.64898/2026.09.11.750886
```

| Setting | Effect in this example |
| --- | --- |
| `chapters` | All six chapters apply. Together they give AlphaPeptTools nine runs per model. |
| `components[].sections` | The main repository has no restriction. Reviewers also get AlphaBase for the run containing QP1, which covers input and output. |
| `excluded_sections` | Reviewers still assess QP4 and QP10. QPDAC displays those verdicts and omits them from the scores. |

**For a tool with one repository**, leave out `sections` on that component. Every run needs at least one repository.

Use a Git tag or full commit hash for `version`. Read the licence from the package metadata or licence file. In <a href="../index.html#/tools/alphapepttools">Tool configurations</a> you can inspect the current YAML. Each report records the commits used for that review.

## Which chapters apply?

Include `general` and `sp` for every tool. The [Software Packaging and Usability chapter](https://github.com/wolski/qpda-partlist-review/blob/main/config/standards/sp.md) covers all languages. One run per model reviews its seven sections together.

Add the following chapters when the documentation or public functions at the selected version show that the tool does this work.

| Chapter | Include it when the tool offers |
| --- | --- |
| `eda` | Summaries, quality control or exploratory plots |
| `regression` | A model the user specifies through a formula, design matrix or covariates. Fixed group comparisons alone don’t qualify. |
| `unsupervised` | Dimensionality reduction such as PCA, or clustering |
| `qp` | Proteomics processing or analysis steps covered by the [QPDA standards](https://github.com/wolski/qpda-partlist-review/blob/main/config/standards/qp.md) |

The [run list](https://github.com/wolski/qpda-partlist-review/blob/main/config/runs.tsv) groups sections for review. Each comparison uses the intersection of its chapters and the tool’s chapters. The same tool keeps its component restrictions and excluded sections across sets.

## Register a comparison

Add one row with a unique ID, title and question in `config/sets.tsv`. Mark exactly one default with `1`. Reserve `all` for scheduling. List the chapters in display order in `config/set_chapters.tsv` and the active tools in `config/set_tools.tsv`. Every member needs an applicable chapter. Choose the role `member` or `reference` for that comparison. Use the optional HTTPS review link to document a reference’s review history. The <a href="../index.html#/tables/sets">Tables view</a> shows the full registry.

Reuse a tool entry when comparing the same software in another set. APB2 alone and the three-component ProteoBridge suite have separate entries and reports because their scope differs. Both entries pin the same APB2 commit.

Give each set its own `prompts/<set>/review.md` and `prompts/<set>/adversary_review.md`. Preview the sets with `qpdac grid review --set all --dry-run`. Each independent round reuses its own eligible reports. Removing a membership leaves other sets intact. When the last membership ends, move the entry to `tools/archived/` and retain earlier reports in their review round.

## Repository statistics

`qpdac profile alphapepttools` writes `tools/alphapepttools.profile.json`. For all active tools, `qpdac grid profile --set all` creates missing profiles and updates them when the entry or profiler changes. Each profile records its own measurement date in `measured_on`.

- <a href="../index.html#/repositories">Repositories</a> shows Git history, contributors, source lines, continuous integration files and available test coverage for each repository. AI attribution comes from commit messages. A missing coverage report leaves the percentage unknown.
- <a href="../index.html#/overview">Overview</a> shows OpenAlex citation counts for the DOIs in `papers` under **Cited by** with **All models** selected.

Profiling reads repository history and published data. It runs no review models and contributes no verdicts to the score.
