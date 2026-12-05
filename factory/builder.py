"""Build + self-verify one Harbor task package from a feature spec."""
from __future__ import annotations

import importlib.metadata
import json
import re
import shutil
from dataclasses import dataclass, field
from pathlib import Path

from . import gitutil
from .runner import TEMPLATES, run_suite
from .spec import apply_edits

LICENSE = "BSD-3-Clause"


@dataclass
class Context:
    repo: Path
    repo_url: str
    ref: str
    base_commit: str
    workdir: Path
    out: Path
    baseline_pass: list[str]
    check_upstream: bool = True
    notes: list[str] = field(default_factory=list)


class BuildError(RuntimeError):
    pass


def _task_toml(ctx: Context, spec: dict, task_id: str) -> str:
    esc = lambda s: s.replace("\\", "\\\\").replace('"', '\\"')
    tags = ", ".join(f'"{esc(t)}"' for t in ("feature", "python", "click", spec["category"]))
    return f'''schema_version = "1.4"

[metadata]
task_id = "{task_id}"
title = "{esc(spec["title"])}"
task_type = "feature-development"
category = "{spec["category"]}"
difficulty = "{spec.get("difficulty", "medium")}"
tags = [{tags}]
repository = "pallets/click"
repository_url = "{ctx.repo_url}"
base_ref = "{ctx.ref}"
base_commit = "{ctx.base_commit}"
license = "{LICENSE}"
language = "python"
test_runner = "pytest"
generated_by = "click-task-factory"

[verifier]
timeout_sec = 900.0

[agent]
timeout_sec = 1800.0

[environment]
build_timeout_sec = 900.0
cpus = 2
memory_mb = 4096
'''


def build_task(ctx: Context, spec: dict, index: int) -> dict:
    slug = spec["slug"]
    task_id = f"click-{index:02d}-{slug}"
    wt_base = ctx.workdir / "wt" / f"{slug}-base"
    wt_new = ctx.workdir / "wt" / f"{slug}-new"
    vdir = ctx.out / "validation" / task_id
    vdir.mkdir(parents=True, exist_ok=True)
    info: dict = {"task_id": task_id, "slug": slug, "warnings": []}

    # 1. the feature must not already exist upstream (at base nor on upstream HEAD)
    for path, needle in spec.get("absent_symbols", []):
        if gitutil.grep_present(ctx.repo, ctx.base_commit, needle, path):
            raise BuildError(f"{task_id}: {needle!r} already exists in {path} at base commit")
        if ctx.check_upstream:
            for rev in ("origin/HEAD",):
                if gitutil.grep_present(ctx.repo, rev, needle, path):
                    info["warnings"].append(f"{needle!r} is present in {rev}: may exist upstream")

    # 2. reference implementation -> patch (always from a pristine checkout of base)
    gitutil.fresh_worktree(ctx.repo, ctx.base_commit, wt_new)
    apply_edits(wt_new, spec["edits"])
    patch = gitutil.diff_against_head(wt_new)
    touched = re.findall(r"^diff --git a/(\S+)", patch, re.M)
    if any(p.startswith("tests/") for p in touched):
        raise BuildError(f"{task_id}: reference patch must not touch tests/")
    gitutil.remove_worktree(ctx.repo, wt_new)

    # 3. the hidden feature tests
    tests_src = vdir / spec["tests_file"]
    tests_src.write_text(spec["tests"])

    # 4. fail-before: feature tests on the untouched base must ALL fail
    gitutil.fresh_worktree(ctx.repo, ctx.base_commit, wt_base)
    before = run_suite(wt_base, vdir / "feature_on_base.json", vdir / "feature_on_base.log",
                       targets=(f"tests/{spec['tests_file']}",), extra_tests=[tests_src])
    prefix = f"tests/{spec['tests_file']}::"
    f2p = sorted(k for k in before if k.startswith(prefix))
    if not f2p:
        raise BuildError(f"{task_id}: feature tests produced no results on base (collection error?)")
    # Tests that already pass before the change are "guard" tests (unchanged-behaviour
    # checks). They are graded as pass_to_pass, never as fail_to_pass.
    guards = [k for k in f2p if before[k] == "passed"]
    f2p = [k for k in f2p if before[k] != "passed"]
    if not f2p:
        raise BuildError(f"{task_id}: no feature test fails on base - tests do not discriminate")
    gitutil.remove_worktree(ctx.repo, wt_base)

    # 5. pass-after + no regressions: reference patch + full suite
    gitutil.fresh_worktree(ctx.repo, ctx.base_commit, wt_new)
    (vdir / "solution.patch").write_text(patch)
    gitutil.git("apply", "--whitespace=nowarn", str(vdir / "solution.patch"), cwd=wt_new)
    after = run_suite(wt_new, vdir / "full_after_patch.json", vdir / "full_after_patch.log",
                      extra_tests=[tests_src])
    failing = [k for k in f2p + guards if after.get(k) != "passed"]
    if failing:
        raise BuildError(f"{task_id}: reference solution fails {len(failing)} feature tests, e.g. {failing[0]}")
    regress = [k for k in ctx.baseline_pass if after.get(k) != "passed"]
    if regress:
        raise BuildError(f"{task_id}: reference solution regresses {len(regress)} existing tests, e.g. {regress[0]}")
    gitutil.remove_worktree(ctx.repo, wt_new)

    # 6. assemble the Harbor package
    tdir = ctx.out / "tasks" / task_id
    if tdir.exists():
        shutil.rmtree(tdir)
    (tdir / "solution").mkdir(parents=True)
    (tdir / "tests").mkdir()
    (tdir / "environment").mkdir()
    (tdir / "instruction.md").write_text(spec["instruction"].strip() + "\n")
    (tdir / "task.toml").write_text(_task_toml(ctx, spec, task_id))
    (tdir / "solution" / "solution.patch").write_text(patch)
    shutil.copy(TEMPLATES / "solve.sh", tdir / "solution" / "solve.sh")
    shutil.copy(tests_src, tdir / "tests" / spec["tests_file"])
    for name in ("test.sh", "grade.py", "reporter.py"):
        shutil.copy(TEMPLATES / name, tdir / "tests" / name)
    (tdir / "tests" / "fail_to_pass.json").write_text(json.dumps(f2p, indent=1) + "\n")
    (tdir / "tests" / "pass_to_pass.json").write_text(json.dumps(sorted(ctx.baseline_pass + guards), indent=0) + "\n")
    (tdir / "tests" / "base_commit.txt").write_text(ctx.base_commit + "\n")
    docker = (TEMPLATES / "Dockerfile.tmpl").read_text()
    docker = (docker.replace("__REPO_URL__", ctx.repo_url)
                    .replace("__BASE_COMMIT__", ctx.base_commit)
                    .replace("__PYTEST_VERSION__", importlib.metadata.version("pytest")))
    (tdir / "environment" / "Dockerfile").write_text(docker)
    for sh in (tdir / "solution" / "solve.sh", tdir / "tests" / "test.sh"):
        sh.chmod(0o755)

    info.update(task_dir=str(tdir), files_touched=touched, patch_lines=patch.count("\n"),
                fail_to_pass=len(f2p), pass_to_pass=len(ctx.baseline_pass) + len(guards),
                guard_tests=guards)
    (vdir / "build.json").write_text(json.dumps(info, indent=2))
    return info
