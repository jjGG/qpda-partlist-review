# Limitations and next steps

**Use QPDAC to find weaknesses.** Before acting on a verdict, ask what a user or contributor would gain from the change. A higher score alone cannot answer that question.

## What can distort a comparison?

| Concern | What to check today |
| --- | --- |
| Different scopes | Compare the same standards. An NA counts in the denominator, while an excluded section drops out. A narrower tool can score lower even when it meets every applicable standard. |
| Uneven coverage | Check which reviewers contributed and how many reports are missing or excluded. A change in the mix of reviewers can move the score even when the software stays the same. |
| Reviewers share a blind spot | Follow the cited lines and read any adversary check. All reviewers can agree about a test without knowing whether it passes. QPDAC reviewers read code and documentation without running the software. |

See [Decisions and their reasons](decisions.md) for the scoring rules and how to inspect the evidence.

## How to guard against benchmark tuning

Public standards help maintainers find gaps. They also make it possible to satisfy the wording of a standard while leaving the underlying problem in place.

For example, SP5.2 asks whether automated checks exercise the installed software. An importer’s `--version` command can succeed even if the distribution omits the files needed to read data. A stronger check installs the package outside the source tree, imports a small table and verifies sample identifiers, values and missing cells.

For a fair comparison, we propose three safeguards.

- **Set the scope before seeing scores.** Record the standards, exclusions and reasons for them. Apply the same rules to comparable tools, including tools maintained by QPDAC contributors.
- **Define success in user terms.** Describe the failure that a proposed fix should prevent. Ask someone outside the tool’s team to check the evidence.
- **Try a fresh example.** For a separate executable benchmark, reserve inputs that developers did not use to tune the change. For the importer, vary sample order and missing cells. Publish the inputs and expected results after evaluation and use fresh cases for the next check.

## Next step with two comparable rounds

Preserve both [review rounds](running.md#review-rounds). Compare verdicts for the same tool, standard and reviewer. Check for changes in scope, prompts, model versions and coverage before attributing a difference to the software.

For each changed verdict, link the two source revisions and record what a user can now do, what evidence supports that conclusion and what remains unverified. Include improvements that the score missed.

This proposed comparison would carry no points. A score change alone gives no evidence of a maintainer’s intent.
