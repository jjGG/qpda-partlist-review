# Review of MethodMark deployments

**Separate the viewer release from the review runner and its results. Keep one repository and one public URL.** Caddy already serves static files independently of review jobs. The remaining coupling is in what the build reads, what the browser loads and what each publisher can overwrite.

## What is already independent

At [ba5564a](https://github.com/wolski/qpda-partlist-review/commit/ba5564aad56efb8e62c5ce2234b36295e47a78ea), three different operations are available.

| Operation | Work it performs |
| --- | --- |
| [Snakemake site target](../workflow.smk#L98) | Requests missing reviews, checks and profiles before building results |
| [`qpdac build-site --set <id>`](../src/qpda_partlist_review/cli.py#L459) | Rebuilds one comparison from saved evidence, then assembles the shared site. No model calls |
| [`qpdac build-site --viewer-only`](../src/qpda_partlist_review/cli.py#L454) | Reuses saved comparisons and guides, then assembles the shared site. No model calls or rescoring |

[Independent download versioning](https://github.com/wolski/qpda-partlist-review/commit/98d4ace) already excludes viewer builds from the [snapshot identity](../src/qpda_partlist_review/snapshot.py#L98). The portal configuration reviewed at `web-apps@ac42988` mounts the site read-only and serves [the public site](https://apps-dev.bfabric.org/qpdac/) under `/qpdac/`. The [Docker workflow](../.github/workflows/docker.yml#L3) publishes the runner image. A viewer edit alone triggers no deployment.

## Blocking findings

### 1. Either publisher can replace the other release

Both [`make publish-site`](../Makefile#L108) and [`qpdac deploy`](../src/qpda_partlist_review/deploy.py#L48) mirror the whole site with `rsync --delete`. A stale checkout can revert the UI when publishing results. A local UI preview can replace public downloads.

On 17 December 2026 all three active exports matched the preview outside their build metadata. Their download histories differed. The table compares the advertised ZIP checksums for each set.

| Public download index | Public ZIPs | Preview ZIPs | Matching SHA-256 values |
| --- | ---: | ---: | ---: |
| [QPDAC](https://apps-dev.bfabric.org/qpdac/sets/qpda/rounds/versions.json) | 2 | 2 | 0 |
| [Scientific data import](https://apps-dev.bfabric.org/qpdac/sets/data_import/rounds/versions.json) | 2 | 2 | 0 |
| [rOpenSci statistical software](https://apps-dev.bfabric.org/qpdac/sets/ropensci_stats/rounds/versions.json) | 1 | 2 | 0 |

All five public ZIP URLs returned HTTP 200. I created empty files at those relative paths in a temporary directory and ran the deploy command's rsync arguments against it with `--dry-run`. **All five paths appeared in the deletion list.** The public site received only read requests. Preserve its history and retire both whole-site writers before enabling separate releases.

### 2. The viewer build can write review history

[`publish_sets`](../src/qpda_partlist_review/publish.py#L230) loads the review registry, can index old rounds and [assign release numbers](../src/qpda_partlist_review/publish.py#L149), then copies every comparison. The [legacy import test](../tests/test_cli.py#L729) confirms this behavior. A local build staged 1.42 MB of viewer files alongside 816 MB of comparison files. These are file sizes, independent of rsync transfer volume.

Meanwhile [a round build](../src/qpda_partlist_review/cli.py#L483) removes the previous result before writing its replacement. A concurrent publisher could read an incomplete set. Give the viewer a self-contained build and make the results publisher consume completed snapshots only.

## Required changes

- **High — Check compatibility before activation.** In a temporary workspace the publisher accepted a format 999 export. The [browser](../viewer/src/qpdac/data.ts#L15) requires format 10. Check candidate releases against the installed counterpart in both directions.
- **High — Make Home independent of any one result.** [Startup](../viewer/src/qpdac/app.ts#L24) loads the default export (4,958,732 bytes for QPDAC) and filters its embedded set list using [injected HTML](../src/qpda_partlist_review/publish.py#L273). A failed default export can block Home and an old export can hide a newly published set. Use a small published catalog for navigation.
- **Medium — Keep display text in the viewer.** [Titles and questions](../src/qpda_partlist_review/features.py#L176) affect [feature scan reuse](../src/qpda_partlist_review/features.py#L51). Consolidate the [card descriptions](../viewer/src/qpdac/shell/home.ts#L6), [tab labels](../viewer/src/qpdac/projections/navigation.ts#L10) and [overview questions](../viewer/src/qpdac/shell/overview.ts#L11) so an editorial change stays a UI release.

## Verdict

**Request changes to the publishing architecture.** Keep the existing static server and independent snapshot numbering. The [implementation plan](PLAN_methodmark_deployments.md) makes the first proof a viewer update and rollback during an active review, with every published download preserved.
