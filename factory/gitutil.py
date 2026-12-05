"""Thin git helpers used by the pipeline (clone, pin a commit, throw-away worktrees)."""
from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path

HASH_RE = re.compile(r"^[0-9a-f]{40}$")


def git(*args: str, cwd: Path | str | None = None, check: bool = True) -> str:
    proc = subprocess.run(
        ["git", *args], cwd=cwd, capture_output=True, text=True
    )
    if check and proc.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} failed: {proc.stderr.strip()}")
    return proc.stdout


def ensure_clone(url: str, dest: Path) -> None:
    if (dest / ".git").exists():
        return
    dest.parent.mkdir(parents=True, exist_ok=True)
    git("clone", "--quiet", url, str(dest))


def resolve_commit(repo: Path, ref: str) -> str:
    """Resolve a tag/branch/hash to a full 40-character commit hash."""
    full = git("rev-parse", "--verify", f"{ref}^{{commit}}", cwd=repo).strip()
    if not HASH_RE.match(full):
        raise RuntimeError(f"{ref!r} did not resolve to a 40-char hash: {full!r}")
    return full


def fresh_worktree(repo: Path, commit: str, path: Path) -> Path:
    """Detached checkout of ``commit`` at ``path`` (any previous one is removed)."""
    remove_worktree(repo, path)
    path.parent.mkdir(parents=True, exist_ok=True)
    git("worktree", "add", "--detach", "--force", str(path), commit, cwd=repo)
    return path


def remove_worktree(repo: Path, path: Path) -> None:
    if path.exists():
        git("worktree", "remove", "--force", str(path), cwd=repo, check=False)
        shutil.rmtree(path, ignore_errors=True)
    git("worktree", "prune", cwd=repo, check=False)


def diff_against_head(worktree: Path) -> str:
    git("add", "-A", cwd=worktree)
    return git("diff", "--cached", "--no-color", "--binary", "HEAD", cwd=worktree)


def grep_present(repo: Path, rev: str, needle: str, path: str) -> bool:
    out = git("grep", "-F", "-l", "--", needle, rev, "--", path, cwd=repo, check=False)
    return bool(out.strip())
