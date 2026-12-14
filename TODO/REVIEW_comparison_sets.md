# Review of the QPDAC comparison sets plan

**Keep one registry and share reviews across sets. Revise the [plan](PLAN_comparison_sets.md) before implementation.** Two decisions affect whether published results can be trusted. Which saved reviews still count, and what triggers a rebuild of the site shared by every set?

## High priority

### 1. Check saved evidence before scheduling adversaries or counting verdicts

[The reuse rule](PLAN_comparison_sets.md#L63) says to exclude mismatches but leaves the source of the expected commits and prompt unspecified. In a temporary copy I changed only the APB2 commit in the suite entry. The current exporter still counted the old General code report, giving 13 Y out of 33 before and after the change.

[Assembly](../src/qpda_partlist_review/assemble.py#L132) selects by tool and chapter. [Prompt rendering](../src/qpda_partlist_review/prompts.py#L134) depends on local clones, which a host receiving [synchronised reports](../Makefile#L94) may lack. I confirmed that export worked without clones while prompt rendering failed.

**Recommendation** — Record the resolved commits for each tool and run in the round, including tags. Reconstruct the expected prompt from those pins and the intended review inputs without requiring a checkout. Use one eligibility check for adversaries, scores, completion counts and reference comparisons. Preserve mismatched evidence with a visible reason. A missing report can be scheduled. An occupied path with stale evidence needs an explicit decision under the [round policy](../docs/running.md#review-rounds).

**Acceptance test** — A synced report with matching evidence counts in both sets on a machine without clones. Changing a pin, prompt or reviewer identity removes it from both scores and blocks an adversary check against the wrong source. Moving the tool between sets leaves matching evidence usable.

### 2. Separate selected jobs from the shared site build

[The plan](PLAN_comparison_sets.md#L57) promises a complete site for every selection. The [site rule](../workflow.smk#L114) tracks reports and profiles from the selected grid. In an isolated dry run restricted to mSMU, adding a newer ProteoBridge report left the site up to date according to Snakemake. Changing a selected report triggered a rebuild.

**Recommendation** — Run only the requested jobs, then build the shared site from all available eligible reports. The simplest option is to rebuild unconditionally when the site stage is requested. Adding every possible report as a required input would launch work outside the selection.

**Acceptance test** — After syncing a report in an unselected set, a selected site build includes it and launches zero jobs for that other set. Removing the report also updates the site.

## Clarify before adding the importer set

### 3. Define the denominator for review coverage

[Completion counts](PLAN_comparison_sets.md#L67) cannot be inferred from observed models. All 58 saved primary reports come from one model. The [grid](../config/review-grid.yaml#L6) has three default primary reviewers and four in the full grid. That gives 66 possible reports for one model, 198 for the default primary selection and 264 for the full grid.

Record the intended reviewer list with the round and export it separately from [observed models](../src/qpda_partlist_review/export.py#L189). Keep coverage stable across machines and filters. In the importer view show SP and coverage prominently. A complete General review alone provides 68 of 89 verdicts and says nothing about the 21 packaging standards.

### 4. Distinguish adding a membership from adding review work

[Membership edits](PLAN_comparison_sets.md#L63) can introduce previously unrequested runs. A tool eligible for General, SP and QP may initially belong only to the importer set. Adding it to the proteomics set introduces three QP runs per model.

Compare the union of requested tool and run pairs before and after the edit. Preview newly required work, reuse matching reports and retain removed reports in the round. Test this alongside the inverse case where adding ProteoBridge to the importer set needs zero additional suite reviews. Update the [automatic discovery test](../tests/test_workflow.py#L45) to cover explicit membership.

### 5. Narrow the claim about reviewer blindness

[The opening claim](PLAN_comparison_sets.md#L3) goes beyond what QPDAC controls. The public READMEs for [lightr](https://raw.githubusercontent.com/ropensci/lightr/master/README.md), [treeio](https://raw.githubusercontent.com/YuLab-SMU/treeio/master/README.md) and [plater](https://raw.githubusercontent.com/ropensci/plater/master/README.md) all carry rOpenSci review badges.

Promise that QPDAC adds no set membership, peer role or score exclusions to the prompt. Keep the pinned source intact. Test that changing roles leaves prompt text identical. Describe these comparisons as independent assessments using the same standards.

## Verified baseline

- 66 current tool and run pairs plus 15 proposed pairs minus 3 shared pairs gives 78 distinct pairs per model.
- A complete ProteoBridge review contributes 98 verdicts to the proteomics set and 89 to the importer set.
- All 58 primary reports passed checks for component pins, completeness, current prompt text and the first recorded message.
- `make check` passed on the current checkout. The two isolated probes exercised today's implementation. The proposed set behavior remains unimplemented.

Keep the single-set migration as the first milestone. Include the stale-report and shared-site tests in that milestone, before adding external tools.
