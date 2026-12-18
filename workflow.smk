# By default, run missing primary reviews for the default models in config/review-grid.yaml.
# The "all" and "site" targets run the selected grid, then rebuild the shared site.
#   .venv/bin/snakemake -s workflow.smk -n                              # what would run
#   .venv/bin/snakemake -s workflow.smk -j 6 --resources qwen=2 deepseek=2 codex=2
# See docs/running.md.

import os
from pathlib import Path

from qpda_partlist_review.workflow import (
    adversary_targets,
    codex_slots,
    default_review_targets,
    endpoint_slots,
    feature_targets,
    feature_adversary_targets,
    local_label_pattern,
    review_targets,
    run_args,
    tool_ids,
)

configfile: "config/review-grid.yaml"

ROOT = Path.cwd()
QPDAC = ".venv/bin/qpdac"
LOCAL_LABELS = local_label_pattern(config)

# Reviews live in a round folder outside git; reviews is a link to it (make round ROUND=<folder>).
# Without the link, runs would land in an untracked folder of the checkout that no sync copies.
if (ROOT / "output").is_dir():
    raise ValueError("Use qpdac grid with --set to select the independent output directory")
if not (ROOT / "reviews").is_symlink():
    raise ValueError("reviews is no round link: make round ROUND=<round folder>")

# Every run redacts the hosts of the pi providers it finds in the pi agent folder. pi runs get
# the folder as --pi-agent-dir; the others read it from here. An option in their params would
# make Snakemake rerun every finished Codex and Claude Code run.
os.environ["PI_CODING_AGENT_DIR"] = str(Path(config["pi_agent_dir"]).expanduser())

wildcard_constraints:
    tool="[a-z0-9_]+",
    run_id="[a-z_]+",
    label="[a-z0-9-]+",
    adv=LOCAL_LABELS,


rule primary_reviews:
    default_target: True
    input:
        default_review_targets(ROOT, config),


REVIEWS = lambda wc: review_targets(ROOT, config)
CHECKS = lambda wc: adversary_targets(ROOT, config)
PROFILES = expand("tools/{tool}.profile.json", tool=tool_ids(ROOT, config))


rule selected_review:
    input: REVIEWS


rule selected_adversary:
    input: REVIEWS, CHECKS


rule selected_features:
    input: lambda wc: feature_targets(ROOT, config)


rule feature_scan:
    wildcard_constraints:
        label=LOCAL_LABELS,
        set_id="[a-z0-9_]+",
        revision="[a-f0-9]{20}",
    output:
        record="reviews/{tool}/features/{set_id}/{revision}/{label}/run.json",
        report="reviews/{tool}/features/{set_id}/{revision}/{label}/features.md",
        session="reviews/{tool}/features/{set_id}/{revision}/{label}/session.jsonl",
        prompt="reviews/{tool}/features/{set_id}/{revision}/{label}/prompt.md",
    params:
        args=lambda wc: run_args(config, wc.label),
    resources:
        qwen=lambda wc: endpoint_slots(config, wc.label, "qwen"),
        deepseek=lambda wc: endpoint_slots(config, wc.label, "deepseek"),
        codex=lambda wc: codex_slots(config, wc.label),
    log: "logs/features/{set_id}/{tool}/{revision}/{label}.log"
    shell:
        "{QPDAC} run {wildcards.tool:q} features --set {wildcards.set_id:q}"
        " {params.args} > {log:q} 2>&1"


rule selected_feature_adversary:
    input: lambda wc: feature_adversary_targets(ROOT, config)


# The input is deliberately a parameter. A missing primary must never trigger discovery.
SCAN = "reviews/{tool}/features/{set_id}/{revision}/{label}"
CHECK = SCAN + "/adversary/{adv}/{check_id}"


rule feature_adversary:
    wildcard_constraints:
        set_id="[a-z0-9_]+",
        revision="[a-f0-9]{20}",
        check_id="[a-f0-9]{20}",
    output:
        record=CHECK + "/run.json",
        report=CHECK + "/adversary.md",
        session=CHECK + "/session.jsonl",
        prompt=CHECK + "/prompt.md",
        structural=CHECK + "/structural.json",
    params:
        report=SCAN + "/features.md",
        args=lambda wc: run_args(config, wc.adv),
    resources:
        qwen=lambda wc: endpoint_slots(config, wc.adv, "qwen"),
    log: "logs/feature-adversary/{set_id}/{tool}/{revision}/{label}/{adv}/{check_id}.log"
    shell:
        "{QPDAC} run {wildcards.tool:q} features --set {wildcards.set_id:q} --kind adversary"
        " --report {params.report:q} {params.args} > {log:q} 2>&1"


rule selected_profile:
    input: PROFILES


# The shared export also sees additions and removals outside this selection.
# A rule with a shell command and no outputs runs every time it is requested.
rule all:
    input: REVIEWS, CHECKS, PROFILES
    log: "logs/site.log"
    params:
        build=(
            f"{QPDAC} --root ../.. build-site --set {config['comparison_set']}"
            if (ROOT / "build").is_symlink() else "make docs"
        )
    shell: "{params.build} > {log:q} 2>&1"


use rule all as site


# Reviews are expensive: inputs are ancient(), so editing a tool entry, the chapters or a
# prompt does not rerun finished reviews. Rerun deliberately with -R review or -f <report.md>.
# qpdac run checks out a tool's components itself on first use; the clones are no input here,
# so cloning never makes finished reviews look outdated.
rule review:
    # A local adversary may read a synced review, but must never rerun its remote model.
    wildcard_constraints:
        label=LOCAL_LABELS,
    input:
        tool=ancient("tools/{tool}.yaml"),
        sources=ancient("config/sources.yaml"),
        prompt=ancient("prompts/review.md"),
    output:
        report="reviews/{tool}/{run_id}/{label}/report.md",
        session="reviews/{tool}/{run_id}/{label}/session.jsonl",
    params:
        args=lambda wc: run_args(config, wc.label),
    resources:
        qwen=lambda wc: endpoint_slots(config, wc.label, "qwen"),
        deepseek=lambda wc: endpoint_slots(config, wc.label, "deepseek"),
        codex=lambda wc: codex_slots(config, wc.label),
    log:
        "logs/review/{tool}/{run_id}/{label}.log",
    shell:
        "{QPDAC} run {wildcards.tool} {wildcards.run_id} {params.args} > {log:q} 2>&1"


rule adversary:
    input:
        report="reviews/{tool}/{run_id}/{label}/report.md",
        session="reviews/{tool}/{run_id}/{label}/session.jsonl",
        prompt=ancient("prompts/adversary_review.md"),
    output:
        report="reviews/{tool}/{run_id}/{label}/adversary/{adv}/adversary.md",
    params:
        args=lambda wc: run_args(config, wc.adv),
    resources:
        qwen=lambda wc: endpoint_slots(config, wc.adv, "qwen"),
        deepseek=lambda wc: endpoint_slots(config, wc.adv, "deepseek"),
        codex=lambda wc: codex_slots(config, wc.adv),
    log:
        "logs/adversary/{tool}/{run_id}/{label}/{adv}.log",
    shell:
        "{QPDAC} run {wildcards.tool} {wildcards.run_id} --kind adversary"
        " --report {input.report:q} {params.args} > {log:q} 2>&1"


rule profile:
    input:
        tool="tools/{tool}.yaml",
        profiler="src/qpda_partlist_review/profile.py",
    output:
        profile="tools/{tool}.profile.json",
    log:
        "logs/profile/{tool}.log",
    shell:
        "{QPDAC} profile {wildcards.tool} > {log:q} 2>&1"
