"""click-task-factory CLI:  python -m factory run [options]"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
import time
from pathlib import Path

from . import gitutil
from .builder import BuildError, Context, build_task
from .runner import assert_uses_worktree, run_suite
from .spec import load_specs
from .validate import diversity, docker_ok, validate_task

ROOT = Path(__file__).resolve().parent.parent


def log(msg: str) -> None:
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def prepare(args) -> Context:
    workdir = Path(args.workdir).resolve()
    out = Path(args.out).resolve()
    repo = workdir / "click"
    log(f"stage 1/4  repository: {args.repo_url} @ {args.ref}")
    gitutil.ensure_clone(args.repo_url, repo)
    base = gitutil.resolve_commit(repo, args.ref)
    log(f"           base_commit = {base}")
    base_wt = gitutil.fresh_worktree(repo, base, workdir / "wt" / "baseline")
    assert_uses_worktree(base_wt)
    vdir = out / "validation"
    vdir.mkdir(parents=True, exist_ok=True)
    runs = [run_suite(base_wt, vdir / f"baseline_{i}.json", vdir / f"baseline_{i}.log") for i in (1, 2)]
    stable = sorted(k for k, v in runs[0].items() if v == "passed" and runs[1].get(k) == "passed")
    unstable = sorted(k for k in runs[0] if (runs[0][k] == "passed") != (runs[1].get(k) == "passed"))
    bad = sorted(k for k, v in runs[0].items() if v not in ("passed", "skipped") and k not in unstable)
    (vdir / "baseline.json").write_text(json.dumps({
        "base_commit": base, "ref": args.ref, "total": len(runs[0]), "stable_passing": len(stable),
        "failing_at_baseline_excluded_from_pass_to_pass": bad, "flaky_excluded": unstable}, indent=2))
    log(f"           baseline: {len(stable)} stable passing, {len(bad)} failing (excluded), {len(unstable)} flaky (excluded)")
    if len(stable) < 1000:
        sys.exit("baseline suite does not look healthy - refusing to build tasks")
    gitutil.remove_worktree(repo, base_wt)
    return Context(repo=repo, repo_url=args.repo_url, ref=args.ref, base_commit=base,
                   workdir=workdir, out=out, baseline_pass=stable)


def cmd_run(args) -> int:
    ctx = prepare(args)
    specs = load_specs(Path(args.features))
    if args.only:
        specs = [s for s in specs if s["slug"] in args.only]
    log(f"stage 2/4  building {len(specs)} task package(s)")
    built, infos, failures = [], [], {}
    for i, spec in enumerate(specs, 1):
        try:
            info = build_task(ctx, spec, i)
            built.append(spec); infos.append(info)
            log(f"           built {info['task_id']}  f2p={info['fail_to_pass']} patch={info['patch_lines']} lines")
        except Exception as e:  # noqa: BLE001
            failures[spec["slug"]] = str(e)
            log(f"           REJECTED {spec['slug']}: {e}")
    results = []
    if not args.no_validate:
        ok, why = docker_ok()
        log(f"stage 3/4  validation matrix (nop/oracle/mutation); harbor-in-docker: {'on' if ok and not args.no_harbor else 'skipped - ' + (why or 'disabled')}")
        for spec, info in zip(built, infos):
            r = validate_task(ctx, spec, info, use_harbor=not args.no_harbor)
            results.append(r)
            m = r["mutation"]
            log(f"           {r['task_id']}: nop={r['nop']['reward']} oracle={r['oracle']['reward']} "
                f"mutants killed {m['killed']}/{m['total']}  -> {'PASS' if r['ok'] else 'FAIL'}")
    for pyc in (ctx.out / "tasks").rglob("__pycache__"):
        shutil.rmtree(pyc, ignore_errors=True)
    log("stage 4/4  report")
    div = diversity(built, infos) if len(built) > 1 else {}
    summary = {"base_commit": ctx.base_commit, "ref": ctx.ref, "tasks_built": len(built),
               "rejected": failures, "validation": results, "diversity": div,
               "all_valid": bool(results) and all(r["ok"] for r in results) and not failures}
    (ctx.out / "validation" / "summary.json").write_text(json.dumps(summary, indent=2))
    write_summary_md(ctx, summary)
    if args.no_validate:
        log("validation skipped (--no-validate): packages built and self-verified by gates A/B only")
        return 0
    log(f"done. all_valid={summary['all_valid']}  see {ctx.out}/validation/SUMMARY.md")
    return 0 if summary["all_valid"] else 1


def write_summary_md(ctx: Context, s: dict) -> None:
    L = ["# Validation summary", "", f"* repository: `pallets/click` @ `{s['ref']}`",
         f"* base_commit: `{s['base_commit']}`", f"* tasks built: {s['tasks_built']}  |  all valid: **{s['all_valid']}**", ""]
    L += ["| task | f2p | nop reward | oracle reward | mutants killed | static | harbor docker |", "|---|---|---|---|---|---|---|"]
    for r in s["validation"]:
        info = json.loads((ctx.out / "validation" / r["task_id"] / "build.json").read_text())
        h = r.get("harbor_nop", {}), r.get("harbor_oracle", {})
        hd = "n/a" if not h[0] else ("skipped (%s)" % h[0].get("reason") if h[0].get("status") == "skipped"
                                      else f"nop={h[0].get('reward')} oracle={h[1].get('reward')}")
        L.append(f"| {r['task_id']} | {info['fail_to_pass']} | {r['nop']['reward']} | {r['oracle']['reward']} | "
                 f"{r['mutation']['killed']}/{r['mutation']['total']} | {'ok' if r['static']['ok'] else r['static']['problems']} | {hd} |")
    if s["rejected"]:
        L += ["", "## Rejected specs", *[f"* `{k}`: {v}" for k, v in s["rejected"].items()]]
    if s.get("diversity"):
        L += ["", "## Task diversity", f"categories: {', '.join(s['diversity']['categories'])}", "",
              "instruction similarity (Jaccard of vocabulary; lower = more different):", ""]
        L += [f"* {k}: {v}" for k, v in s["diversity"]["instruction_jaccard"].items()]
    (ctx.out / "validation" / "SUMMARY.md").write_text("\n".join(L) + "\n")


def main() -> int:
    ap = argparse.ArgumentParser(prog="factory", description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="clone -> baseline -> build tasks -> validate -> report")
    r.add_argument("--repo-url", default="https://github.com/pallets/click.git")
    r.add_argument("--ref", default="8.5.1", help="tag / commit to start from (full hash is recorded)")
    r.add_argument("--workdir", default=str(ROOT / ".work"))
    r.add_argument("--out", default=str(ROOT / "output"))
    r.add_argument("--features", default=str(ROOT / "features"))
    r.add_argument("--only", nargs="*", help="only these feature slugs")
    r.add_argument("--no-validate", action="store_true")
    r.add_argument("--no-harbor", action="store_true", help="skip `harbor run` even if Docker is available")
    r.set_defaults(fn=cmd_run)
    args = ap.parse_args()
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
