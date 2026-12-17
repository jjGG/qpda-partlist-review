# Plan for independent MethodMark deployments

**A viewer release must be possible while a review is running.** A completed review must be publishable later without reverting that viewer. Keep the existing repository, read-only Caddy mount and [public URL](https://apps-dev.bfabric.org/qpdac/). The [review](REVIEW_methodmark_deployments.md) documents the current risks.

## Two deployments and one data contract

| Deployment | Inputs | Owns | Trigger |
| --- | --- | --- | --- |
| Review runner | Verified checkout and matching Docker image, pinned tools, prompts, model configuration | Private rounds, evidence and the producer of public results | Explicit runner update or review request |
| MethodMark viewer | Verified GitHub build of the UI and portable viewer | HTML, hashed assets, portable viewer ZIP and viewer revision | Approved UI release |

The runner writes private evidence. A separate publication step on the runner side reads a completed snapshot and publishes selected results. It can reuse saved evidence without starting reviews. Updating the runner leaves all public files alone. The viewer reads public results over HTTP and needs no model credentials, round mount or access to the runner checkout.

```text
Pinned runner → saved evidence → explicit results publication → catalog + immutable sets
                                                                          ↓
Verified UI build → static viewer release ────────────────────→ MethodMark in the browser
```

## Implementation order

### 1. Protect existing releases

- [x] Inventory public indexes, ZIPs, JSON files and evidence links. Reconcile the runner's release ledgers against the published ZIP checksums. Preserve public numbers, filenames, timestamps and bytes. Keep conflicting preview archives private. Block any attempt to reuse a published number for a different ZIP.
- [x] Rehearse migration in a temporary site with the [five public download paths](REVIEW_methodmark_deployments.md#1-either-publisher-can-replace-the-other-release) and divergent preview history. Keep the existing site available for recovery.

### 2. Separate the builders

- [x] Extract viewer packaging from [the publisher](../src/qpda_partlist_review/publish.py#L70). Build the static files and portable ZIP from packaged resources alone. Record the viewer commit, checksums and supported catalog and export formats.
- [x] Give the results builder exclusive ownership of exports, [guides and evidence pages](../src/qpda_partlist_review/site.py#L100), archives and numbering. Generate them from the same frozen inputs in a fresh directory. Move legacy indexing to an explicit import operation.
- [x] Keep [`build-site`](../src/qpda_partlist_review/cli.py#L443) as a local preview that combines both outputs. Make `--viewer-only` read saved results without writing history. Keep [the workflow](../workflow.smk#L98) independent of public deployment.

### 3. Make the catalog the browser entry point

- [x] Define a catalog schema beside [the export schema](../schema/qpdac.schema.json). Have the results publisher write a generation ID, ordered set IDs, default set, titles, release numbers, export formats, checksums and relative URLs for each immutable export, guide tree and download index. Retain unchanged set references on a single-set update.
- [x] Change [startup](../viewer/src/qpdac/app.ts#L24), [routing](../viewer/src/qpdac/routes.ts#L96) and [links](../viewer/src/qpdac/links.ts#L8) to use one catalog generation per page load. Fetch only the chosen set. A broken set must leave Home and the other tabs usable.
- [x] Keep presentation text in a typed viewer table keyed by set ID, with published titles for new sets. Show viewer revision separately from [export provenance](../viewer/src/qpdac/shell/qpdac-app.ts#L94). Preserve hash links, standalone exports, `?data=` and [offline formats 1 and 10](../src/qpda_partlist_review/portable.py#L23).

### 4. Install and roll back independently

- [x] Add a GitHub viewer artifact for an exact CI-passing commit on `main`. Verify its digest on installation. Document and approve this independent path in the [deployment rules](../AGENTS.md#deployment-to-39) before use. Retain the Docker, idle-runner, checkout and image revision checks for runner updates.
- [x] Keep the mount fixed. Stage releases on the same filesystem. Switch the UI through one atomically replaced relative link, `ui/current`, serving the root HTML and viewer ZIP through it. Retain old hashed assets for open tabs.
- [x] Switch the catalog at `sets/current/catalog.json` and legacy set aliases through a separate link, `sets/current`. Point catalog entries directly at immutable generations so an open page can still fetch matching evidence. Keep numbered download URLs append-only. A results rollback selects earlier data in a new catalog while retaining every published download.
- [x] Serialize only activation. Under one short lock, reject a stale base generation, unsupported formats, invalid set IDs, missing files and checksum mismatches. Apply the same checks to rollback. For a format change, deploy a reader supporting both formats first.
- [x] Rehearse under the real URL prefix with a read-only mount. Retire [`make publish-site`](../Makefile#L108) and [`qpdac deploy`](../src/qpda_partlist_review/deploy.py#L77) for this site. Use a distinct destination at cutover so old clients still targeting the previous directory cannot overwrite the new site.
- [x] Rehearse seeding the verified public history and activating the catalog-aware viewer. Update the [operator guide](../docs/running.md#publish-methodmark).
- [ ] Complete the live cutover with the portal operator. Verify the staged site, switch the Caddy mount once and retain the old mount for migration rollback.

## Acceptance tests

| Exercise | Required result |
| --- | --- |
| Build the UI without a round, registry or endpoints. Install and roll it back during a review | Runner checkout, image, review process, catalog, releases and public file hashes for results stay unchanged |
| Publish one set from saved evidence | Zero model calls. Other sets, viewer commit, assets and portable ZIP remain unchanged |
| Interrupt staging, race two publishers or submit format 999 | Last compatible pair stays usable. A stale or invalid candidate cannot activate |
| Open Home with the default export unavailable | All published cards appear without fetching an export. A healthy comparison still opens |
| Follow old links after either rollback | Existing ZIP and JSON URLs return the original bytes. Evidence, guides, bookmarks and offline viewing still work |

Cover the boundaries in [Python tests](../tests/) and [viewer tests](../tests/web/). Add release checks through [the existing hooks](../.pre-commit-config.yaml) and run `make check` before handoff.
