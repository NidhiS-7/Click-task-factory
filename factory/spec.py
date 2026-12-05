"""Feature specs: declarative description of one task (instruction, reference edits, tests)."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

REQUIRED = ("slug", "title", "instruction", "edits", "tests_file", "tests")


class EditError(RuntimeError):
    pass


def load_specs(directory: Path) -> list[dict]:
    specs = []
    for p in sorted(directory.glob("f*.py")) + sorted(directory.glob("*.json")):
        if p.suffix == ".py":
            mod_spec = importlib.util.spec_from_file_location(p.stem, p)
            mod = importlib.util.module_from_spec(mod_spec)
            mod_spec.loader.exec_module(mod)
            spec = dict(mod.SPEC)
        else:
            spec = json.loads(p.read_text())
            spec["edits"] = [tuple(e.values()) if isinstance(e, dict) else tuple(e) for e in spec["edits"]]
            spec["mutants"] = {k: [tuple(e.values()) if isinstance(e, dict) else tuple(e) for e in v]
                               for k, v in spec.get("mutants", {}).items()}
        missing = [k for k in REQUIRED if k not in spec]
        if missing:
            raise ValueError(f"{p.name}: missing keys {missing}")
        spec["_source"] = p.name
        specs.append(spec)
    slugs = [s["slug"] for s in specs]
    if len(set(slugs)) != len(slugs):
        raise ValueError("duplicate slugs in feature specs")
    return specs


def apply_edits(root: Path, edits) -> None:
    """Exact-match replacement; every `old` must occur exactly once (reproducible patch)."""
    for path, old, new in edits:
        f = root / path
        text = f.read_text()
        n = text.count(old)
        if n != 1:
            raise EditError(f"{path}: expected exactly 1 occurrence of anchor, found {n}: {old[:70]!r}")
        f.write_text(text.replace(old, new))
