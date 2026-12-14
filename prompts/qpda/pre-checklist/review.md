Review one run of one tool. This prompt holds everything you need besides the code, in the parts that follow this task: the rules, the run's standards, its feature rows and the report template.

Tool: {tool}
Run: {run}
Components, each a read-only copy at the given commit:
{components}

Write the report to ./report.md in the current directory, following the report template exactly. Do not modify ./src/. Work without asking questions; record anything you could not check under "Not run".
