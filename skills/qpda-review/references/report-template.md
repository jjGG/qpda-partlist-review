One file per tool × run. Adapted from rOpenSci's report template for AI-assisted package reviews, as plain Markdown. The qpda package reads the YAML block. Fill the required fields, follow the omission rules for optional fields, and keep the keys and verdict values exactly as below. Fill every Markdown section and write "none" for sections without entries.

## YAML header

```yaml
---
title: "<tool> — <run title>: AI-assisted review"
author: "<person accountable> (AI-assisted, <harness> <harness version> / <model>)"
date: <YYYY-MM-DD>
qpda:
  schema: 2
  kind: review
  tool: <tool id from the prompt>
  run: <run id from the prompt>
  components:
    - name: <component name from the prompt, including capitalisation>
      repository: <URL from the prompt>
      version: <tag or commit from the prompt>
      commit: <full commit SHA from the prompt>
  harness: <e.g. claude-code 2.1.309 | pi 1.8.0>
  model: <model id>
  skill: qpda-review
  verdicts:
    - standard: <code of a standard of the run's sections, e.g. G2.13 or QP5.1>
      verdict: "Y" | "N" | "NA"
      reason: "<one line>. See <N>."
  features:
    - label: <feature row label of the run, copied exactly from the Feature rows part>
      status: "found" | "not found" | "unclear"
      implementation: "<function, option or GUI action that offers it; leave out when not found>"
      evidence: "<pinned URL of the implementing code with #L anchors. Omit if unavailable for unclear or not found.>"
      documentation: "<pinned URL of the tool's documentation with #L anchors. Omit if unavailable for unclear or not found.>"
      note: "<only for unclear: why you could not decide>"
  new_features:
    - label: "<proposed neutral label for a feature no row covers>"
      implementation: "<function, option or GUI action>"
      evidence: "<pinned URL of the implementing code, with #L anchors>"
      documentation: "<pinned URL of the tool's documentation of it, with #L anchors>"
  defects:
    - summary: "<one line: what contradicts the documented design, or what breaks a standard outside the documented entry points it concerns>"
      evidence: "<pinned URL with #L anchors>"
      standard: "<code of the run's standard it breaks, e.g. G2.15; leave out when it breaks none>"
  not_run:
    - "<what could not be checked, and why>"
---
```

`features` has one entry per feature row of the run, in the order of the Feature rows part, and is an empty list (`features: []`) when the run's sections have no feature rows. `new_features` is an empty list (`new_features: []`) when every feature found has a row. `defects` is an empty list (`defects: []`) when none were noticed. Defects never change a verdict or a score; they are reported to the tool's authors, under the standard they name.

`verdicts` has one entry per standard of the run's sections, sub-items included, in chapter order, as rOpenSci's compliance assessment judges every standard individually. Verdict values, exactly one of:

- `"Y"`: the standard is met at the pinned version; the details give the evidence
- `"N"`: the tool does what the standard concerns but its documented design does not meet it; the details give the evidence of what the design lacks
- `"NA"`: the standard does not apply: the workflow stage is delegated elsewhere or the concept is absent from the tool's scope; the reason justifies it in one sentence

There is no "partial". If a standard is half met, give N and say in the reason what is met and what is not.

## Body sections

```markdown
# Prompt

> <the Task part of the prompt, without its heading, verbatim>

# Skill

qpda-review: the Rules part of the prompt.

# Method

- Components read: <name> at <commit>, ...
- Commands run, verbatim, with their exit status
- Nothing of the tool was installed or executed; tests were read, not run. All evidence is source-traced.
- No files in `./src/` were modified.

# Headline

<two or three sentences: what the run's sections cover in this tool, then the counts Y / N / NA and the proportion Y / (Y + N + NA)>

# Verdicts

| Standard | Verdict | Reason |
| --- | --- | --- |
| <code> | Y | <one line>. See 1. |

# Features

| Feature | Status | Implementation |
| --- | --- | --- |
| <row label> | found | [<function or option>](<pinned code URL>), [documentation](<pinned URL>) |
| <row label> | not found | |
| <row label> | unclear | <what exists, and why undecided> |

New features (no row yet):

| Proposed label | Implementation |
| --- | --- |
| <label> | [<function or option>](<pinned URL>) |

# Details

## 1. <standard code>: <short heading>

<one or two paragraphs: what you looked at and why it supports the verdict>

- [<label>](<GitHub blob URL at the commit the prompt gives, with #L line anchors>)
- [<label>](<URL>)

## 2. ...

# Defects noticed

- <code or a test that contradicts the documented design, or code that breaks a standard outside the documented entry points it concerns (name its code), with a pinned link; "none" if none were noticed>

# Not run

- <what was not checked, and why; "none" if everything was checked>
```

Rules for evidence links:

- Link to `https://github.com/<owner>/<repo>/blob/<commit SHA>/<path>#L<start>-L<end>`, using the full commit SHA the prompt gives, never a branch or tag name
- Take every line range from a line-numbered read of the file (`nl -ba`), never from memory
- Documentation pages count as evidence only if they are in the repository at that commit (vignettes, README, man pages, docs/)
- A test file counts as evidence that a behaviour is tested when its assertions cover that behaviour; tests are read, never run
