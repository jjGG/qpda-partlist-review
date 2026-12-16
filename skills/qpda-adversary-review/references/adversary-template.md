One file per checked report. The YAML block is machine-read by the qpda package: keep the keys and values exactly as below.

## YAML header

```yaml
---
title: "<tool> — <run title>: adversary review"
author: "<person accountable> (AI-assisted, <harness> <harness version> / <model>)"
date: <YYYY-MM-DD>
qpda:
  schema: 2
  kind: adversary
  tool: <tool id>
  run: <run id>
  reviewed_report:
    harness: <harness of the checked report>
    model: <model of the checked report>
  harness: <your harness and version>
  model: <your model id>
  skill: qpda-adversary-review
  prompt_check: "passed" | "failed"
  verdict_checks:
    - standard: <standard code from the report>
      outcome: "confirmed" | "disputed"
      reason: "<one line>. See <N>."
  not_run:
    - "<what could not be checked, and why>"
---
```

Outcome values:

- verdict checks: `"confirmed"` when the evidence at the pinned commit supports the report's verdict; `"disputed"` when it does not, or when the session digest shows the reviewer never looked at the cited evidence

## Body sections

```markdown
# Prompt

> <the Task part of the prompt, without its heading, verbatim>

# Method

- Components read: <name> at <commit>
- Session read: <what the session digest shows was read or run, in one list>
- Prompt check: <passed/failed, quoted from the Prompt check part>

# Headline

<two or three sentences: how many verdicts confirmed and disputed>

# Verdict checks

| Standard | Report verdict | Outcome | Reason |
| --- | --- | --- | --- |

# Details

## 1. <standard code>: <short heading>

<what you checked, what you found, why it confirms or disputes>

- [<label>](<GitHub blob URL at the pinned commit with #L anchors>)

# Not run

- <...>
```
