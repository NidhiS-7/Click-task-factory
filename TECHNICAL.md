# Technical explanation

## 1. Problem framing
Track 1 asks for a *factory*, not hand-made tasks. Our factory turns
`(repository, commit, feature spec)` into a Harbor 0.25.x package **and proves it valid**
without a human in the loop. Judges weight repeatability first, so every decision below
favours deterministic, re-runnable behaviour over cleverness.

## 2. Repository & commit
`pallets/click`, tag **8.5.1**, commit `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`
(resolved from the tag at run time, validated as 40 hex chars, written to
`task.toml:metadata.base_commit` and `tests/base_commit.txt`). Why click: pure Python,
fast suite (~2.4k tests, ~6 s) so full-suite regression checks are affordable for every
task and every mutant; a mature codebase with clean seams for features.
The baseline stage runs the suite twice; stable-passing tests become `pass_to_pass`.
Tests failing at baseline (24 in our sandbox: the pager tests need `less`, which the
Dockerfile installs) or flaky are excluded and listed in `output/validation/baseline.json`.

## 3. Pipeline stages and the three gates
| gate | check | catches |
|---|---|---|
| A fail-before | hidden feature tests run on the *pristine* base | tests that pass without the feature (non-discriminating); collection errors |
| B pass-after  | reference patch + full suite | broken reference; **regressions** (e.g. our first ByteSize draft imported `decimal` and failed `test_light_imports`) |
| C novelty     | symbol must be absent at base commit (hard fail) and on `origin/HEAD` (warning) | features that already exist upstream |
Anchored edits must match exactly once, else the build aborts.
Tests that already pass at base (e.g. "unlimited by default") are kept as **guard tests**
and graded as `pass_to_pass`, never `fail_to_pass`.

These gates were not decorative: during development they rejected five of our own
first-draft specs (two wrong hand-computed test expectations, one import-weight regression,
and two tests that passed on the base for the wrong reason), each fixed before packaging.

## 4. Validation matrix (what `output/validation/` records)
* **static** - required files, 40-char hash, non-overlapping f2p/p2p, instruction does not
  mention hidden test names, harbor `Task()` loads the package, `harbor lint` (only the
  `shared-verifier` advisory is tolerated: the verifier must see the agent's edited `/app`;
  Harbor copies `/tests` in only at verification time and `grade.py` restores pristine upstream `tests/` from
  `base_commit` first, so existing tests cannot be weakened).
* **nop** reward 0.0 (and 0 regressions) - **oracle** reward 1.0.
* **mutation testing**: 29 deliberately broken variants of the reference solutions
  (off-by-one bounds, wrong unit multiplier, swapped alignment, defaults counted as
  conflicts, ...). Each must score < 1.0. All are killed; rewards show *partial credit* working.
* **harbor-in-docker**: runs `harbor run -a nop/oracle` when Docker is up. In the authoring
  sandbox Docker was unavailable, so this layer was substituted by (a) running the identical
  `tests/test.sh`+`grade.py` natively and (b) a clean-venv reproduction of the Dockerfile
  steps (shallow fetch of the commit by hash, `pip install -e .`) giving nop 0.0 / oracle 1.0.
  **Judges' Docker run is the authoritative one; see Limitations.**

## 5. Task variation strategy
Five tasks, five different *kinds* of change in five different modules - not rewordings:

| task | area / module | behavioural dimension |
|---|---|---|
| ByteSize type | `types.py` | value parsing, exact arithmetic, bounds |
| Group aliases | `core.py` Group | name resolution, canonical names, help rendering, registration errors |
| `conflicts_with` | `core.py` Option/Command | cross-parameter validation; parameter *sources* (CLI vs env vs default) |
| `format_table` | `formatting.py` | pure function, ANSI-aware width, alignment rules |
| `prompt(max_attempts)` | `termui.py` | interactive loop, counting rules, `Abort` |
Pairwise instruction vocabulary Jaccard similarity is 0.08-0.18 (`SUMMARY.md`).
Each spec has 'trap' rules that distinguish a careful implementation from a lazy one
(float vs exact bytes, alias vs canonical name, env/default don't conflict, confirm
mismatches share the retry budget, ANSI width, atomic registration).

## 6. Task quality choices
* `instruction.md` is a precise public-API contract (names, signatures, error text where
  tests assert it, edge cases) so hidden tests never test unstated behaviour.
* Reward: 0.0 on any regression, 1.0 on full pass, else fraction of fail_to_pass (spec).
* Dockerfile fetches **only** the base commit (`--depth 1`): no future history to read.
* `security`: no network/credentials needed by any test; no vulnerability tasks.

## 7. Models, tools, reused components (declaration)
* **Claude (Anthropic)** assisted in authoring the pipeline code, feature specs and docs.
* Runtime pipeline uses **no LLM** (fully deterministic). `factory/propose.py` is an optional
  Claude-based spec proposer (model via `$PROPOSER_MODEL`); it was **not** used to produce the
  shipped samples and has not been exercised end-to-end.
* Reused: Harbor 0.25.0 (task model/linter/runner), pytest, git. The verifier's SWE-bench-style
  fail_to_pass / pass_to_pass convention follows the hackathon spec.

## 8. Limitations / honesty notes
* Harbor-in-Docker was **not executed** by us (no Docker in the authoring sandbox).
  The Dockerfile mirrors steps we did execute in a clean venv, but `apt-get`/`less` and the base
  image were not exercised.
* Pager tests (`less`) are excluded from `pass_to_pass` because they failed in our sandbox; in
  Docker they would pass, so p2p is conservative.
* `pytest` version in the image is pinned to the version used to measure p2p.
* Hidden tests encode *our* reading of each spec; a different valid implementation could
  differ on unspecified details - which is why instructions pin messages/edge cases.
* The walkthrough video must be recorded by the team (`DEMO.md` has the script).
