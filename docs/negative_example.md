# Why not a ticked table

**PrePAIReD gets a cross for differential-expression testing.** Does that mean it falls short? PrePAIReD is a preprocessing workflow. Testing comes later, outside its stated scope. A single cross hides that distinction.

The example comes from Supplementary Table 1 in [Lemke et al., bioRxiv v1, 30 November 2026, PDF pp. 40–41](https://www.biorxiv.org/content/10.64898/2026.11.27.769732v1.full.pdf#page=40). It compares six tools on twelve capabilities.

| What a tick or cross leaves open | What to check in QPDAC |
| --- | --- |
| Does the standard apply? | **NA** means it falls outside the tool’s scope. **N** means it applies and the tool falls short. Both count towards the denominator unless the section is excluded. |
| Which version did the reviewer inspect? | Open the report for the date, model and exact commits. Follow the links to the cited lines. |
| Does the method handle the data appropriately? | A feature records that a method exists. A standard can ask, for example, whether imputation uses group labels before testing and how the analysis accounts for that choice. |
| Did anyone check the claim? | Follow **Checked by** on the report to read the second model’s assessment. **No adversary review yet** means the check is still missing. |

## Which software was compared?

The table gives PrePAIReD a tick and the other five tools a cross for running in a container without user interaction. That row also requires a workflow manager and declarative configuration.

The prolfqua column names the R library. Its companion application, prolfquapp, documents a [YAML workflow that runs in Docker](https://github.com/prolfqua/prolfquapp/blob/ed8404d5cf2614ccb9f4c2f0d1e701ed0a8cc0f6/README.md#differential-expression-analysis-workflow-with-prolfquapp). The table leaves it unclear whether the authors included the application. A <a href="tool-entry/index.html">tool entry</a> makes that choice explicit by listing each repository.

## Public source history

This snapshot records the public sources checked on **9 December 2026**. The preprint gives no assessment date or version identifiers, so these links cannot establish which revisions the authors assessed.

| Tool named in the table | Scope | Latest public commit or release |
| --- | --- | --- |
| Perseus | Interactive desktop platform for proteomics and other omics | The original paper's core source link is unavailable. Cox Lab's download page offers [Perseus 3.0.1.0](https://maxquant.org/download_asset/perseus/latest). [Perseus paper](https://doi.org/10.1038/nmeth.3901) |
| NormalyzerDE | Normalization evaluation and differential-expression utilities | 22 Apr 2026 [`172959e`, upstream `devel`](https://github.com/ComputationalProteomics/NormalyzerDE/commit/172959e0bd190b656dd78f94e7cf3799df61f06d). Bioconductor has a newer [23 Nov 2026 version bump, `ec606af`](https://github.com/bioc/NormalyzerDE/commit/ec606afeee93b4ff9cb10e28758494badfee2f33). |
| MS-DAP | Downstream pipeline for quantitative proteomics | 9 May 2026 [`8af3905`, `master`, release 1.2.4](https://github.com/ftwkoopmans/msdap/commit/8af39053b3b0df82601ee63d75eda275b7cedf6a) |
| prolfqua | R library for proteomics differential expression | 9 Dec 2026 [`ab6ac80`, `main`](https://github.com/fgcz/prolfqua/commit/ab6ac80d9152a546e5bc551a1a7ae9c408b42c4e). The companion application reached [`ed8404d` on 7 Dec 2026](https://github.com/prolfqua/prolfquapp/commit/ed8404d5cf2614ccb9f4c2f0d1e701ed0a8cc0f6). |
| AlphaPeptStats | Python package and GUI for statistical analysis of proteomics data | 12 Nov 2025 [`2ba79d2`, `main`](https://github.com/MannLabs/alphapeptstats/commit/2ba79d2dd13d8864cd4086b1ec7991027e4d8e2d). Latest release [v0.7.2, 6 Nov 2025](https://github.com/MannLabs/alphapeptstats/releases/tag/v0.7.2). |
| PrePAIReD | The authors' modular preprocessing workflow | 8 Dec 2026 [`2d3d90c`, `main`](https://github.com/Ralser-lab/PrePAIReD/commit/2d3d90c35ba3d0d63c10f4f7ac137783771a7dac) |

[AlphaPeptStats](https://github.com/MannLabs/alphapeptstats#license) and [AlphaPeptTools](https://mannlabs.github.io/alphapepttools/) are separate packages. QPDAC archived the AlphaPeptStats entry and kept its earlier reviews. AlphaPeptTools has its own configuration.
