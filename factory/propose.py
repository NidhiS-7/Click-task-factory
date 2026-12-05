"""OPTIONAL stage: let an LLM propose NEW feature specs (more tasks than the bundled five).

The LLM only *proposes*; every proposal then goes through exactly the same deterministic
gates as hand-written specs (anchors must match once, tests must fail on base, pass with
the reference patch, no regressions, mutants must be killed). Anything failing is rejected
-- so a hallucinating model cannot produce an invalid task, only a rejected one.

Needs `pip install anthropic` and ANTHROPIC_API_KEY. Model: $PROPOSER_MODEL.
"""
from __future__ import annotations

import json
import os
import re
from pathlib import Path

PROMPT = """You are generating ONE new feature-development task for the Python library
pallets/click at the commit below. Output ONLY a JSON object with keys:
slug, title, category, difficulty, absent_symbols ([[path, symbol]]), instruction (markdown,
a precise public-API spec; never mention tests), edits ([{{"path","old","new"}}] exact-match
anchors that each occur exactly once in the file; implement the feature), tests_file
(test_feature_<slug>.py), tests (pytest source; import click inside tests only; must fail
before the edits and pass after), mutants ({{name: [{{"path","old","new"}}]}} anchors in the
PATCHED code that break the feature).
Rules: new behaviour only (no bug fixes); must not exist upstream; must differ substantively
from these existing tasks: {existing}. Focus area: {area}.
Relevant source excerpts:
{excerpts}
"""


def propose(repo_wt: Path, existing_titles: list[str], area: str, files: list[str],
            out_dir: Path, feedback: str = "") -> Path:
    import anthropic  # imported lazily: optional dependency

    excerpts = "\n".join(f"### {f}\n{(repo_wt / f).read_text()[:12000]}" for f in files)
    msg = PROMPT.format(existing=existing_titles, area=area, excerpts=excerpts)
    if feedback:
        msg += f"\nYour previous attempt was rejected by the validation gates: {feedback}\nFix it."
    client = anthropic.Anthropic()
    resp = client.messages.create(model=os.environ.get("PROPOSER_MODEL", "claude-sonnet-5-5"),
                                  max_tokens=16000, messages=[{"role": "user", "content": msg}])
    text = "".join(b.text for b in resp.content if b.type == "text")
    obj = json.loads(re.search(r"\{.*\}", text, re.S).group(0))
    obj["edits"] = [[e["path"], e["old"], e["new"]] for e in obj["edits"]]
    obj["mutants"] = {k: [[e["path"], e["old"], e["new"]] for e in v] for k, v in obj.get("mutants", {}).items()}
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"f9_{obj['slug'].replace('-', '_')}.json"
    path.write_text(json.dumps(obj, indent=2))
    return path
