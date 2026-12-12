# Decisions and their reasons

The design choices behind this comparison, each with the reason it was made. Most were taken while building the first version in December 2026, and several were corrections after a first attempt went wrong.

## What is compared

### Why are tools reviewed in chapters, sections and runs?

A tool is a composition. prolfqua is a statistics library and prolfquapp is the application built on it; other tools combine a workflow manager with R or Python modules. A table with one row per capability and one column per tool marks a normalisation library down for having no graphical interface, although it never claimed one.

We use rOpenSci's nomenclature. Standards come in chapters, each with numbered sections; a tool is reviewed in the chapters that fit it, as an rOpenSci package chooses its categories, and every standard of every section is judged, with NA where its concern is absent from the tool. A run covers a few sections of one chapter that the agent reads the same code for: the general chapter in two runs, documentation and tests (G1, G5) and the code (G2 to G4); QPDA's chapter in three, data preparation (QP1 to QP4), the statistical model (QP5 to QP7) and use and tracing (QP8 to QP10).

### Why does the regression chapter need a model the user specifies?

rOpenSci's regression standards concern a model the user specifies: its formula, its inputs, how it is fitted and what it returns. In the pilot of December 2026, proteopy, which offers group tests only, got NA on 135 of its 144 regression verdicts, and NA counts in the score. DAPAR, whose limma tests build the design from the sample table, split the models on whether the chapter applies. A tool therefore gets the chapter when its API lets the user specify the model, by a formula, a design matrix or a list of covariates; fixed group comparisons do not count, even when a linear model is fitted underneath.

### Why do features carry no verdict?

A feature such as imputation is a fact about a tool. Ticked tables count it as a merit, and counting rewards the tool with the longest list, which is usually the one whose authors wrote the list.

So the feature rows only record what exists, with a link to the code. Whether what exists is sound is the job of the standards.

### Where do the standards come from?

Four chapters are [rOpenSci statistical software standards](https://stats-devguide.ropensci.org/standards.html): general, exploratory data analysis, regression and unsupervised learning. They were written by other people for another purpose, so nobody can say they were shaped around one of the tools, including ours. Every standard of a chapter is judged; an earlier version judged 32 standards picked per step, with no rule recorded for the choice. The pinned copy is in `standards/`.

rOpenSci wrote the chapters for R. Our versions in [config/standards/](https://github.com/wolski/qpda-partlist-review/blob/main/config/standards/) say what an entry checks wherever it names an R function, class or tool, for example a precondition check instead of `match.arg()`, so that tools in any language can be judged. The explanatory prose between the entries is reworded the same way, naming an R function only as one example next to a Python one, and every link is replaced by a short statement of what it pointed to, so the chapters need nothing outside themselves. Each reworded entry or paragraph links to its original. Typical Y and Typical N examples are added to a standard when reviews disagree on it.

QPDA's own chapter, [qp](https://github.com/wolski/qpda-partlist-review/blob/main/config/standards/qp.md), has one section per analysis step, from IO to UI, with the feature rows of that step. Its 16 standards say when they are met, why they matter and what typically earns a Y or an N. Two concerns run through them. Unbiasedness asks whether a step uses the group labels before testing, as group-aware imputation and filtering do, and whether the tool accounts for it. Provenance asks whether the output records what happened to each value: observed, filtered or imputed.

A tool entry lists the chapters the tool is reviewed in. Sections a tool leaves out are still reviewed but left out of its scores, so a tool that excludes a section and still meets its standards shows.

### Why is each standard judged on its own?

rOpenSci assesses every standard individually, with Y, N or NA, and so do we ([run-srr-compliance](https://github.com/ropensci-review-tools/ropensci-skills/blob/main/skills/run-srr-compliance/SKILL.md)). Grouping standards into broader criteria hid which standard failed, and the grouping itself was an undocumented first draft. One difference: our Y means met at the pinned version, as an `@srrstats` tag does; rOpenSci's pre-submission estimate also counts a standard achievable with reasonable effort.

### Why is there no "partial" verdict?

A standard that is half met gets N, and the one-line reason says which half is met. Either way the reader sees what is missing, which "partial" would not show.

### Why is there no overall score or ranking?

Overview shows the share Y / (Y + N + NA) of recorded verdicts, as rOpenSci computes it, by tool and chapter, for all models together or for one model. Verdicts on sections a tool excludes are shown but left out of its score. Skipped reviews contribute no votes. The Comparison shows the individual verdicts and reasons.

### Does this replace a benchmark?

No. A review shows what a tool offers and how its design is documented. How well it performs on data with known truth needs a benchmark, and this project does not do that.

## What a review looks at

### Why do verdicts judge the documented design and not hunt for bugs?

In the first test runs, two models reviewed the same step of one of our own tools. One went beyond reading, wrote its own experiment, found a real defect and gave N. The other read the same code and gave Y. The verdict depended on how deeply the reviewer probed, and that is a property of the reviewer.

Verdicts now judge the documented design: the documentation, the tests, and the code of the documented entry points. A defect that a reviewer notices in passing goes on a separate list for the tool's authors and never changes a verdict. That includes code that breaks a standard outside the documented entry points the standard concerns: the defect names the standard, and the verdict stays with the entry points. In the pilot of December 2026, one model often gave N for a single such breach where the others gave Y.

### Why do reviews never run the tool's code?

The agent works on the reviewer's own computer with the reviewer's rights. Installing a tool and running its tests means running other people's code there. For tools we know that is an ordinary risk. Once outside authors submit tools, a pull request would decide what runs on a reviewer's machine.

The rule also keeps reviews comparable, because no verdict depends on whether a test suite happened to install. It is in place for now and may be revisited.

### Why must every link point at a pinned commit?

A branch moves. A link to a branch shows a later reader different code from what the reviewer saw. Every feature link therefore starts with the repository and the full commit hash, and a report whose links do not is rejected when the run is collected.

### Why is "unclear" a valid answer?

Without it a reviewer who cannot decide has to guess, and a guess looks exactly like a finding. "Unclear" covers code that no documentation describes, documentation with no code behind it, and partial matches, each with a sentence saying why.

## What goes in and what comes out

### Why is the input for a tool only its repository, version and papers?

The first version asked the submitter to declare the tool's features, with a link for each. That made the comparison a collection of claims by interested parties, which is what a ticked table is.

Now the same form goes to every tool, and the review fills it in. What a tool offers is an output, found in the code, and the second review checks it.

### What happens when a review finds a method that has no row?

The review proposes a row with a neutral label that names the method and not the tool's function. If the row is merged into the feature rows, it becomes part of the form for every tool. Tools reviewed earlier show the new row as not yet checked until their run is reviewed again.

### Where can I find the PSI terminology?

The [feature list](https://github.com/wolski/qpda-partlist-review/blob/main/config/features.tsv) defines the rows used in these reviews. Selected rows link to terms from the [draft PSI-Quant TSV](https://github.com/wolski/qpda-partlist-review/blob/main/config/vocabularies/psi-quant-overlap.tsv). The Features catalog shows those links and the term definitions. Follow [PSI-Quant-CV](https://github.com/HUPO-PSI/PSI-Quant-CV) for the upstream vocabulary.

### Why are citations and repository history measured by a script?

So that every tool is measured the same way on the same day. Numbers reported by a submitter would differ in source and date.

## How a review is run

### Who runs the reviews?

The authors of a tool run the reviews of their own tool and submit them as a pull request, with the session files. Reviewers from outside the tool's team then check them. The first rounds were run by us to fill the comparison and to test the skills.

### Why a fixed prompt?

Wording steers a model. If each submitter wrote their own prompt, nobody could tell a property of the tool from a property of the prompt. The prompt is rendered from fixed sources: a task template with three placeholders, the review skill, the chapter's intro and the full text of the run's sections. Every model reviewing a tool and run gets the same text, each run keeps it as `prompt.md`, and a script checks that the first message of every session equals it. The viewer's Prompts tab shows that text for every review, and each report page links it as `prompt.txt`.

### Why is the full agent session published with each report?

A report says what the reviewer concluded. The session shows what it opened, searched and skipped. The second review uses it: a verdict that cites lines the reviewer never opened is disputed, even if it happens to be right.

Report pages link the session. Sessions make up most of the data and stay out of git; each review round goes to Zenodo as one zip, sessions included ([review rounds](running.md#review-rounds)).

### Why are the reviewer's own settings switched off?

Coding agents load personal instruction files, memories and extra skills. Those differ between people and would make two runs of the same review differ for reasons nobody can see. Each run starts in a directory with only a read-only copy of the tool's code, and everything else it reads is in the prompt.

The reviewed repository is treated the same way from the other side. Its text is material to assess, and instructions found in it, including ones addressed to AI reviewers, are not followed.

### Why does a second review try to refute the first?

A single review by a model is an unverified claim. The second review opens every cited line again and marks each verdict as confirmed or disputed, and each found feature as confirmed or a false claim.

It is never done by the model that wrote the report, because a model tends to find its own reasoning convincing. For the same reason, before a tool's reviews are merged, two people from outside that tool's team each add a check of their own. For prolfqua, that cannot be us.

### Why are several models used?

Models disagree, and the disagreement is information. The tables show each model's answer side by side, so a reader sees where a verdict is stable and where it depends on the reviewer. Qwen and DeepSeek are open-weights models run locally; Codex is hosted.

## Scope

### Which tools can be reviewed?

Open-source tools that take precursor, peptide or protein tables and return a processed matrix, differential-expression results, or both. The source and the tests must be public, because the evidence is links into them. Closed-source tools cannot be reviewed this way.

A release on CRAN, Bioconductor or PyPI is not required. A git tag or commit is enough to pin a version.

### Why does the comparison show fewer tools than were reviewed?

The review grid and the site hold the tools of the current outreach round: ours, and those whose developers are contacted in that round. Tools reviewed earlier are not dropped. Their entries wait in `tools/archived/` and their reports stay in the round that reviewed them; moving an entry back to `tools/` reviews the tool again in the current round and returns it to the site.

### What was borrowed?

The review skill is a generalisation of the [rOpenSci review skills](https://github.com/ropensci-review-tools/ropensci-skills) beyond R. Several rules of the second review were adopted from published adversarial review skills: the checker is never the finder, a line range is read with line numbers before it is cited, and "unclear" is preferred over a guess.
