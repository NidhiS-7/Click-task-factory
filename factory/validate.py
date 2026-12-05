"""Validation matrix for generated task packages.

For every task:
  nop     - untouched repo            -> reward must be 0.0, no regressions
  oracle  - reference patch applied   -> reward must be 1.0
  mutation- oracle + a deliberately broken variant of the reference
            -> reward must be < 1.0 ("killed"); a survivor means weak tests
  harbor  - real `harbor run -a nop/oracle` inside Docker (when Docker is available)
  static  - harbor's own Task loader parses the package; structure/schema checks
Everything runs the SAME tests/test.sh + grade.py that the Harbor verifier runs.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import tempfile
from itertools import combinations
from pathlib import Path

from . import gitutil
from .builder import Context
from .runner import PYTHON
from .spec import apply_edits


def _reward(task_dir: Path, wt: Path, logs: Path, oracle: bool) -> dict:
    env = dict(os.environ)
    env.update(PYTHONDONTWRITEBYTECODE="1", APP_DIR=str(wt), TESTS_DIR=str(task_dir / "tests"), LOG_DIR=str(logs),
               SOLUTION_DIR=str(task_dir / "solution"),
               PYTHONPATH=os.pathsep.join([str(wt / "src")] + ([os.environ["PYTHONPATH"]] if os.environ.get("PYTHONPATH") else [])))
    if oracle:
        subprocess.run(["bash", str(task_dir / "solution" / "solve.sh")], env=env, check=True,
                       capture_output=True)
    proc = subprocess.run(["bash", str(task_dir / "tests" / "test.sh")], env=env, cwd=wt,
                          capture_output=True, text=True)
    rfile = logs / "reward.txt"
    reward = float(rfile.read_text()) if rfile.exists() else None
    details = json.loads((logs / "reward_details.json").read_text()) if (logs / "reward_details.json").exists() else {}
    return {"reward": reward, "details": details, "stdout": proc.stdout.strip()}


def emulate(ctx: Context, task_dir: Path, vdir: Path, mode: str, mutant=None) -> dict:
    name = f"{task_dir.name}-{mode}" + (f"-{mutant[0]}" if mutant else "")
    wt = ctx.workdir / "wt" / name
    gitutil.fresh_worktree(ctx.repo, ctx.base_commit, wt)
    try:
        logs = vdir / "logs" / name
        if logs.exists():
            shutil.rmtree(logs)
        oracle = mode in ("oracle", "mutation")
        if mode == "mutation":
            # apply reference, then break it
            env = dict(os.environ, APP_DIR=str(wt), SOLUTION_DIR=str(task_dir / "solution"))
            subprocess.run(["bash", str(task_dir / "solution" / "solve.sh")], env=env, check=True, capture_output=True)
            apply_edits(wt, mutant[1])
            oracle = False
        return _reward(task_dir, wt, logs, oracle)
    finally:
        gitutil.remove_worktree(ctx.repo, wt)


def docker_ok() -> tuple[bool, str]:
    if not shutil.which("docker"):
        return False, "docker binary not found"
    p = subprocess.run(["docker", "info"], capture_output=True, text=True)
    return (p.returncode == 0, "" if p.returncode == 0 else "docker daemon not reachable")


def harbor_run(task_dir: Path, vdir: Path, agent: str) -> dict:
    ok, why = docker_ok()
    if not ok:
        return {"status": "skipped", "reason": why}
    out = vdir / f"harbor_{agent}"
    cmd = ["harbor", "run", "-p", str(task_dir), "-a", agent, "-k", "1", "-o", str(out), "--no-delete", "-y"]
    p = subprocess.run(cmd, capture_output=True, text=True)
    (vdir / f"harbor_{agent}.log").write_text(p.stdout + "\n" + p.stderr)
    rewards = [float(f.read_text()) for f in out.rglob("reward.txt") if f.read_text().strip()]
    return {"status": "ran", "returncode": p.returncode, "reward": rewards[0] if rewards else None}


def static_checks(task_dir: Path) -> dict:
    problems = []
    for rel in ("instruction.md", "task.toml", "environment/Dockerfile", "solution/solve.sh",
                "solution/solution.patch", "tests/test.sh", "tests/fail_to_pass.json",
                "tests/pass_to_pass.json"):
        if not (task_dir / rel).is_file() or (task_dir / rel).stat().st_size == 0:
            problems.append(f"missing/empty {rel}")
    toml = (task_dir / "task.toml").read_text()
    m = re.search(r'base_commit\s*=\s*"([0-9a-f]+)"', toml)
    if not m or len(m.group(1)) != 40:
        problems.append("task.toml base_commit is not a 40-char hash")
    f2p = json.loads((task_dir / "tests/fail_to_pass.json").read_text())
    p2p = json.loads((task_dir / "tests/pass_to_pass.json").read_text())
    if not f2p or not p2p or set(f2p) & set(p2p):
        problems.append("fail_to_pass / pass_to_pass invalid or overlapping")
    instr = (task_dir / "instruction.md").read_text()
    leaked = [t for t in f2p[:50] if "::" in t and t.split("::")[1].split("[")[0] in instr]
    if leaked:
        problems.append(f"instruction mentions hidden test names: {leaked[:3]}")
    try:
        from harbor.models.task.task import Task  # type: ignore
        Task(task_dir)
        harbor_loads = True
    except ImportError:
        harbor_loads = None
    except Exception as e:  # noqa: BLE001
        harbor_loads = False
        problems.append(f"harbor Task() failed to load: {e}")
    lint = []
    if shutil.which("harbor"):
        p = subprocess.run(["harbor", "lint", str(task_dir)], capture_output=True, text=True)
        lint = [ln.strip() for ln in (p.stdout + p.stderr).splitlines() if "[" in ln and "]" in ln]
        # `shared-verifier` is inherent to SWE-bench style grading (verifier must see the
        # agent's edited /app); everything else is a real finding.
        problems += [f"harbor lint: {ln}" for ln in lint if "[shared-verifier]" not in ln]
    return {"problems": problems, "harbor_task_loads": harbor_loads,
            "harbor_lint": lint or ("clean" if shutil.which("harbor") else "harbor not on PATH"),
            "ok": not problems}


def diversity(specs: list[dict], infos: list[dict]) -> dict:
    tok = lambda s: set(re.findall(r"[a-z_]{4,}", s.lower()))
    sims = {}
    for (a, ia), (b, ib) in combinations(list(zip(specs, infos)), 2):
        ta, tb = tok(a["instruction"]), tok(b["instruction"])
        sims[f"{ia['slug']} x {ib['slug']}"] = round(len(ta & tb) / len(ta | tb), 3)
    return {"instruction_jaccard": sims,
            "categories": sorted({s["category"] for s in specs}),
            "files_touched": {i["slug"]: i["files_touched"] for i in infos}}


def validate_task(ctx: Context, spec: dict, info: dict, use_harbor: bool = True) -> dict:
    task_dir = Path(info["task_dir"])
    vdir = ctx.out / "validation" / info["task_id"]
    res: dict = {"task_id": info["task_id"]}
    res["static"] = static_checks(task_dir)
    nop = emulate(ctx, task_dir, vdir, "nop")
    res["nop"] = {"reward": nop["reward"], "expected": 0.0,
                  "regressions": nop["details"].get("pass_to_pass", {}).get("total", 0)
                  - nop["details"].get("pass_to_pass", {}).get("passed", 0),
                  "pass": nop["reward"] == 0.0}
    orc = emulate(ctx, task_dir, vdir, "oracle")
    res["oracle"] = {"reward": orc["reward"], "expected": 1.0, "pass": orc["reward"] == 1.0}
    muts = {}
    for name, edits in spec.get("mutants", {}).items():
        r = emulate(ctx, task_dir, vdir, "mutation", mutant=(name, edits))
        muts[name] = {"reward": r["reward"], "killed": r["reward"] is not None and r["reward"] < 1.0}
    res["mutation"] = {"total": len(muts), "killed": sum(m["killed"] for m in muts.values()),
                       "mutants": muts}
    if use_harbor:
        res["harbor_nop"] = harbor_run(task_dir, vdir, "nop")
        res["harbor_oracle"] = harbor_run(task_dir, vdir, "oracle")
    res["ok"] = (res["static"]["ok"] and res["nop"]["pass"] and res["oracle"]["pass"]
                 and res["mutation"]["killed"] == res["mutation"]["total"])
    (vdir / "validation.json").write_text(json.dumps(res, indent=2))
    return res
