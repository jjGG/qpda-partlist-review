# Static adversary review for feature scans

Have Qwen check whether the pinned source supports each feature claim. A citation can pass [location validation](../src/qpda_partlist_review/citations.py) and still point to the wrong function or to a code path that rejects the requested operation.

Keep this review offline and read-only. Read source, documentation, examples and test assertions. Never install, import or execute the reviewed software or run its tests. Any future runtime verification belongs in a separate, isolated workflow.

## Review each claim

- [x] Add a separate adversary step to the [Snakemake workflow](../workflow.smk) that reads an existing [feature scan](../skills/qpdac-feature-scan/SKILL.md). Use a fresh session and the same pinned components. Label same-model and cross-model checks. Reuse valid scans without repeating discovery.
- [x] Check public entry points, findings for existing features and proposed features. Follow the documented call through wrappers and dispatch to the implementation. Check relevant options, defaults, dependencies and limitations.
- [x] For a **not found** claim, inspect the original search record and look for alternative names and supported routes. A failed search alone cannot establish absence. For an **unclear** finding, identify what the evidence resolves and what remains uncertain.
- [x] Return one verdict per claim with a short rationale and pinned file and line references. Distinguish evidence from implementation, documentation and test assertions. Record any remaining gap.

| Verdict | Meaning |
| --- | --- |
| Confirmed | The available evidence supports the claim within its stated scope. |
| Contradicted | The evidence directly conflicts with the claim. Cite the conflicting code or a counterexample. |
| Insufficient evidence | The available sources leave the claim unresolved. Explain what is missing. |

## Done when

- [x] A test fixture advertises CSV export and accepts `format="csv"`, but the CSV branch raises `NotImplementedError`. The expected verdict is **Contradicted** even though the citation is valid.
- [x] An R fixture routes a public generic to a method that implements the feature. The reviewer can cite the method as **Confirmed**. If dispatch cannot be resolved from the pinned sources, the verdict is **Insufficient evidence**.
- [x] Each check is stored separately and tied to the comparison set, tool, exact scan, source revisions and reviewers. A missing or stale check appears as **Unchecked**. The original findings remain intact.
- [x] The feature matrix and [consolidation draft](../scripts/feature_consolidation/consolidate.py) show the primary claim and adversary evidence together. Disagreements remain visible for maintainer review. No verdict changes chapter scores or automatically adds a catalogue entry.
