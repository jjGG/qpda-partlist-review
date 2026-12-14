## Tool and runs

- Tool: <!-- id from tools/ -->
- Runs in this pull request: <!-- run ids from config/runs.tsv -->
- Your relation to the tool: <!-- author | contributor | user | competitor -->

## Submission checklist

Per report (one tool × one run):

- [ ] Report from the qpda-review skill's template; YAML header with tool, components, version, run, date, one verdict per standard of the run's sections
- [ ] Each verdict Y / N / NA, with a one-line reason and evidence links pinned to the reviewed version; NA justified in one sentence
- [ ] Author line: person, harness, model; for a local model also the weights tag or hash and the quantisation
- [ ] Commit of this repository's skills used
- [ ] Session file, native format, one per report
- [ ] `qpdac check-prompt` passes: the session's first user message equals the rendered prompt template
- [ ] Redactions stated
- [ ] Run setup stated: fresh empty directory, user-level instruction files off, loaded instruction files listed
- [ ] "Not run" section: what the agent could not do

Per pull request:

- [ ] One tool per pull request
- [ ] Tool entry: repositories, pinned versions, licences, languages, paper DOIs; nothing else
- [ ] Every run of the tool's chapters reviewed; standards that do not apply are NA
- [ ] New feature rows proposed by the reports added to `config/features.tsv`, then `qpdac sync`

Merge gate (for maintainers):

- [ ] Two adversary reviews from outside the tool's team, each with report and session file
- [ ] Every disputed verdict, false feature claim and duplicate new row resolved
