#!/bin/bash
# Harbor verifier entrypoint. Runs from the task WORKDIR (/app).
# grade.py writes /logs/verifier/reward.txt (see grade.py for the formula).
python "${TESTS_DIR:-/tests}/grade.py"
