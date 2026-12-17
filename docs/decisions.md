# Decisions and their reasons

**Four Y, one N and one NA give 4/6, displayed as 67%.** To interpret that score, check which chapters the tool covers and which models reviewed it.

## Scoring

<a href="../index.html#/overview">Overview</a> orders tools by their **Overall** score. MethodMark pools the verdicts from all included sections across the tool’s chapters and calculates **Y / (Y + N + NA)**. Chapters with more verdicts contribute more to the result.

| What you see | How it affects the score |
| --- | --- |
| Y | The documented design meets the standard. Counts in the numerator and denominator. |
| N | The design falls short. Counts in the denominator. The reason explains what is missing, including any partial support. |
| NA | The standard does not apply. It still counts in the denominator. |
| Excluded section | The verdicts remain visible in **Comparison** and contribute nothing to the score. |
| Missing review | Adds no verdicts. A dash means there is no score to display. |

**All models** pools the original verdicts. Select one model to see its results alone. An adversary can dispute a verdict, but the original still counts.

## Comparison sets

Choose a comparison on **Home**. The comparison tabs change the question, tools and chapters displayed across the site. **QPDAC** includes General, EDA, Regression, Unsupervised and QP. **Scientific data import** includes Software Packaging and Usability (SP), followed by General. Each set stores its own two General reports per reviewer for ProteoBridge. Per model, the suite has 77 counted standards in proteomics (68 General and nine QP) and 89 in scientific data import (68 General and 21 SP).

Coverage shows how many required primary reports passed validation out of the number of runs expected across the selected reviewers. The site counts adversary checks separately. Missing or stale reports contribute no votes. A high score based on a single run can therefore have low coverage.

In the importer set, select APB2 or ProteoBridge under **Potential improvements** and choose one reviewer. A standard appears only when that reviewer gives the member N and every reference Y. A missing, excluded or NA verdict prevents a flag. Expand a standard to read reasons and follow links to the original reports and any adversary dispute. Reference roles have no effect on scores. Review links document the packages’ rOpenSci history. The comparison provides suggestions for authors and sets no pyOpenSci acceptance threshold.

## Scope

QPDAC compares open-source tools that turn proteomics quantification tables into processed matrices or differential-expression results. A review needs public source code and tests at a reproducible version. Measuring performance on data with known truth requires a separate benchmark.

A <a href="tool-entry/index.html">tool entry</a> selects the chapters that fit the tool. For example, the regression chapter covers models users specify through a formula, design matrix or covariates. A fixed two-group test can fit a linear model internally without giving users that choice.

- **Chapter.** Four chapters adapt the [rOpenSci standards](https://stats-devguide.ropensci.org/standards.html) for use across languages. QPDA adds two chapters of its own. [Quantitative Proteomics Downstream Analysis](https://github.com/wolski/qpda-partlist-review/blob/main/config/standards/qp.md) asks how tools avoid bias and preserve the history of each value. [Software Packaging and Usability](https://github.com/wolski/qpda-partlist-review/blob/main/config/standards/sp.md) asks how scientists can install, use, contribute to and cite a tool.
- **Section.** QP3 groups questions about normalisation.
- **Run.** The data preparation run groups QP1–QP4 so the reviewer can follow the same data through those steps.

## Evidence

A feature and a standard answer different questions about the same code.

| Question | What the reviewer records |
| --- | --- |
| Does the tool offer quantile normalisation? | A feature marked **found**, **not found** or **unclear**. Features carry no points. |
| Can the user recover the original intensities afterwards? | A verdict for standard **QP3.0**, with a reason and evidence at the reviewed commit. |

The [review instructions](https://github.com/wolski/qpda-partlist-review/blob/main/skills/qpda-review/SKILL.md) adapt the [rOpenSci review skills](https://github.com/ropensci-review-tools/ropensci-skills). Reviewers read the documentation, tests and code behind documented entry points. They never install or execute the tool, so verdicts do not depend on the reviewer’s machine.

QPDA drew the 21 Software Packaging and Usability standards from the [pyOpenSci review guide](https://www.pyopensci.org/software-peer-review/how-to/reviewer-guide.html) and applies them across languages. For example, SP5.2 checks whether the project's automation exercises the installed software through its public interface. The evidence is the installation and test code at the reviewed commit.

Reviewers record incidental defects under **Defects noticed**. This keeps a verdict about the documented design separate from a bug discovered elsewhere.

A reviewer can propose a missing feature for all tools. Earlier reviews leave the new row unchecked until a reviewer examines it. See <a href="term_requests/index.html">Term requests</a> for the vocabulary behind the labels.

**Repository statistics and citations** come from Git and OpenAlex. Each profile records its own `measured_on` date. These measurements describe the project and have no effect on its score.

## Independent checks

For a given tool and run, all models receive the same prompt and a read-only copy of the same code. Personal instructions are disabled. The saved session lets a reader check whether the model actually opened the lines it cited.

1. Open a report in <a href="../index.html#/reviews">Reviews</a>. Follow the evidence links or inspect the saved prompt and session.
2. Look for **Checked by** and follow the model’s name to its adversary review. **No adversary review yet** means the report has no published check.
3. The second model checks the cited code and the session. It can dispute an answer even when the conclusion looks right, for example if the first model never opened the cited file.

The <a href="running/index.html">review pipeline</a> pairs the models. For contributed reviews, the [submission checklist](https://github.com/wolski/qpda-partlist-review/blob/main/.github/pull_request_template.md) also calls for checks by two people outside the tool’s team.
