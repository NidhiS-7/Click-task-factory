"""Tiny pytest plugin: writes {nodeid: outcome} JSON to $REPORT_PATH.

Used both by the pipeline and (copied into every task's tests/ dir) by the
Harbor verifier, so the same bookkeeping decides reward everywhere.
"""
import json
import os

_results = {}


def pytest_runtest_logreport(report):
    nid = report.nodeid
    if report.when == "setup":
        if report.failed:
            _results[nid] = "error"
        elif report.skipped:
            _results[nid] = "skipped"
    elif report.when == "call":
        _results[nid] = report.outcome  # passed / failed / skipped
    elif report.when == "teardown" and report.failed and _results.get(nid) == "passed":
        _results[nid] = "error"


def pytest_sessionfinish(session, exitstatus):
    path = os.environ.get("REPORT_PATH")
    if path:
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        with open(path, "w") as fh:
            json.dump(_results, fh, indent=0, sort_keys=True)
