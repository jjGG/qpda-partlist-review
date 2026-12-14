## Software Packaging and Usability {#standards-sp}

Can another scientist discover, install, understand, use and contribute to this software? QPDA drew these language-independent standards from the pyOpenSci Software Peer Review Guidebook. The numbering and verdicts belong to QPDA.

Assess the tool as a whole across the components supplied for this run. Shared instructions count for every component they explicitly cover. Read the pinned documentation, metadata, tests and automation without installing or running anything. A link can identify a resource, but only local evidence establishes what it contains.

Every tool has users and a release or source distribution. Missing documentation, tests or project policies earn N where required, even if the whole section lacks evidence. Reserve NA for an inapplicable requirement and explain why it cannot apply.

References: pyOpenSci [Reviewer Guide](https://www.pyopensci.org/software-peer-review/how-to/reviewer-guide.html), [Author Guide](https://www.pyopensci.org/software-peer-review/how-to/author-guide.html), [review template](https://github.com/pyOpenSci/software-peer-review/blob/abfe04e52af18e14dc2ad518727ee239942535c8/appendices/review-template.md) and [editor checks](https://github.com/pyOpenSci/software-peer-review/blob/abfe04e52af18e14dc2ad518727ee239942535c8/appendices/editor-in-chief-checks.md).

### Purpose and scope

Read the project description as a scientist deciding where the tool fits in a workflow. G1.1 separately covers the history of algorithm implementations.

- [**SP1.0**]{#SP1_0} *The software states the problem it solves.*
  - **Why** A reader needs to recognise the task before choosing a tool.
  - **Typical Y** The introduction explains that the tool converts protein intensity tables into annotated matrices for downstream analysis.
  - **Typical N** The introduction calls the tool a proteomics toolkit without identifying a task.
- [**SP1.1**]{#SP1_1} *The intended users and scientific applications are identified.*
  - **Why** A reader needs to know whose work the software supports.
  - **Typical Y** The guide addresses core facility analysts comparing protein abundances across experimental groups.
  - **Typical N** The guide lists accepted file formats without describing who would use them or for what analysis.
- [**SP1.2**]{#SP1_2} *The software explains its relationship to alternative and complementary tools.*
  - **Why** A scientist needs to decide when to choose this tool and how to combine it with others.
  - **Typical Y** The documentation explains when to choose another package and which upstream or downstream tools exchange data with this one.
  - **Typical N** A list of related packages gives no guidance on their roles.

### Installation and dependencies

Check the installation path offered to users. A hosted service that requires no local installation can receive NA for SP2.0. Its own runtime and dependencies still fall within scope.

- [**SP2.0**]{#SP2_0} *Installation instructions are provided for users.*
  - **Why** A new user needs a route from a distribution or source checkout to a usable installation.
  - **Typical Y** The guide gives the installation command or walks the user through an installer, including any prerequisite steps.
  - **Typical N** A download link leaves users to work out how to build or install the software.
- [**SP2.1**]{#SP2_1} *Supported runtime versions and system requirements are documented.*
  - **Why** Users need to know whether their environment can run the software.
  - **Typical Y** The guide or package metadata identifies supported runtime versions and any platform restrictions or external programs required.
  - **Typical N** Only a developer's environment snapshot records the versions used on one machine.
- [**SP2.2**]{#SP2_2} *Runtime dependencies are explicitly declared in machine-readable form.*
  - **Why** Installation tools need to know which other software to supply.
  - **Typical Y** A package manifest or environment specification lists the direct runtime requirements, including those for optional functionality where applicable.
  - **Typical N** A required library appears only in prose or as an incidental dependency of another package.
  - **Typical NA** The software needs only the runtime and its standard library.

### Getting started

Follow one documented example on paper. Assess the inputs made available to users here. G5.1 separately covers datasets used in tests.

- [**SP3.0**]{#SP3_0} *A quickstart demonstrates a representative workflow from input to output.*
  - **Why** The first example should show how the steps fit together.
  - **Typical Y** A short tutorial reads a table, applies a documented operation and displays or saves the result.
  - **Typical N** The only example imports the package or opens an empty application.
- [**SP3.1**]{#SP3_1} *Example data are supplied or accompanied by explicit retrieval instructions.*
  - **Why** Users need the same starting point as the example.
  - **Typical Y** The example constructs its input, names a supplied file or gives precise instructions for retrieving the data.
  - **Typical N** The example reads an unexplained file on the author's machine.
- [**SP3.2**]{#SP3_2} *Expected results are shown and explained sufficiently for users to verify their first run.*
  - **Why** Users need to recognise a successful outcome.
  - **Typical Y** The tutorial shows a result table and explains the expected number of rows and what each row represents.
  - **Typical N** The tutorial ends at a command with no indication of what users should see.

### Interface and usability

Identify the public operations from exports, commands and user-facing actions in the components under review. Exclude internal helpers. One example can cover several operations if it shows how to use each. G1.4 separately covers the format of function documentation.

- [**SP4.0**]{#SP4_0} *Users can locate the documentation for every public entry point.*
  - **Why** Users need a route from the product or its guide to the relevant help.
  - **Typical Y** A reference index, command help or in-application help leads to documentation for each entry point.
  - **Typical N** Some public operations can be discovered only by reading the implementation.
- [**SP4.1**]{#SP4_1} *Public operations document their inputs, defaults and outputs.*
  - **Why** A user needs to predict what an operation will accept and what will change.
  - **Typical Y** The reference explains required inputs, defaults for optional settings and the values returned, files written or state changed.
  - **Typical N** The reference lists parameter names but leaves the meaning of the output unexplained.
- [**SP4.2**]{#SP4_2} *Every public operation has a usage example.*
  - **Why** An example shows how to supply valid inputs and combine settings.
  - **Typical Y** Each operation appears in an example call, command or illustrated sequence of actions.
  - **Typical N** The main workflow has a tutorial but a second public command has only a synopsis.

### Automated quality assurance

Trace instructions and automation to the test commands they invoke. Judge how tests run and whether they reach the installed product. G5 separately covers what the tests verify.

- [**SP5.0**]{#SP5_0} *Instructions describe how to run the test suite locally.*
  - **Why** Contributors need to check their changes before submitting them.
  - **Typical Y** The contributor guide gives the setup steps and command for running the suite locally.
  - **Typical N** The repository contains tests but leaves contributors to reconstruct the command from CI logs.
- [**SP5.1**]{#SP5_1} *Continuous integration automatically runs tests on proposed code changes.*
  - **Why** Maintainers need test feedback while they can still revise a change.
  - **Typical Y** A pull request or equivalent pre-merge trigger starts a job that invokes the test suite.
  - **Typical N** Tests run only after merging, on release or by manual request.
- [**SP5.2**]{#SP5_2} *Automated checks exercise the installed software through its public interface.*
  - **Why** A source checkout can hide files or entry points missing from a distribution.
  - **Typical Y** A check installs a built package and calls its public API or command outside the source tree.
  - **Typical N** All checks load code directly from the checkout, bypassing installation.

### Community and contribution

Look for instructions and policies that the project adopts for users and contributors. A shared policy counts when the project explicitly applies it.

- [**SP6.0**]{#SP6_0} *Users are told how to report problems and request support.*
  - **Why** Users need to know where to take a bug report or a usage question.
  - **Typical Y** The guide directs both kinds of requests to an issue tracker or names a channel for each.
  - **Typical N** The project lists maintainers but gives no route for reporting problems or asking for help.
- [**SP6.1**]{#SP6_1} *Contributors are given instructions for setting up a development environment and submitting changes.*
  - **Why** A first contribution requires a working checkout and a way to offer the change.
  - **Typical Y** The guide explains how to install development dependencies and submit a patch or pull request.
  - **Typical N** The project welcomes contributions but omits the development setup or submission procedure.
- [**SP6.2**]{#SP6_2} *The project provides a code of conduct.*
  - **Why** Participants need to know which behaviour the project expects.
  - **Typical Y** The repository contains a code of conduct or explicitly adopts a named, linked code.
  - **Typical N** A general invitation to be friendly is the only guidance.

### Metadata and citation

Check the identity and credit information the project supplies for this software. G1.0 separately covers the scientific literature behind the methods.

- [**SP7.0**]{#SP7_0} *Machine-readable metadata identify the software and its version.*
  - **Why** A result should be traceable to a specific software release.
  - **Typical Y** A manifest declares the project name and version or specifies how the build derives the version from a tag.
  - **Typical N** The version appears only in prose in the release notes.
- [**SP7.1**]{#SP7_1} *Authors, maintainers and a contact channel are identified.*
  - **Why** Users need to distinguish credit for the work from responsibility for its upkeep.
  - **Typical Y** The project names its authors and maintenance team and explains how to reach the team.
  - **Typical N** A contributor list gives no indication of who maintains the tool or how to contact them.
- [**SP7.2**]{#SP7_2} *The software provides explicit citation instructions.*
  - **Why** Researchers need to know how the project asks to be credited.
  - **Typical Y** A citation file or guide supplies the preferred software citation or explicitly requests citation of a named paper.
  - **Typical N** The documentation cites method papers without identifying what to cite for use of the software.
