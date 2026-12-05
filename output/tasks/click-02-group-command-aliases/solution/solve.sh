#!/bin/bash
# Oracle: apply the reference implementation to the repository.
set -euo pipefail
APP_DIR="${APP_DIR:-/app}"
SOLUTION_DIR="${SOLUTION_DIR:-/solution}"
cd "$APP_DIR"
git apply --whitespace=nowarn "$SOLUTION_DIR/solution.patch"
