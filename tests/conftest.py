"""Dec 19 (Dan): tests marked serial (the speed check) measure CPU time, which a loaded machine inflates (23-24 s in a
16-worker run, 11.7 s alone, limit 20). In a parallel run (pytest-xdist, -n) they are skipped; run them alone after
with: python -m pytest -q tests -m serial"""
import os

import pytest


def pytest_collection_modifyitems(config, items):
    if os.environ.get("PYTEST_XDIST_WORKER") is None:
        return
    skip = pytest.mark.skip(reason="serial: run alone with  python -m pytest -q tests -m serial")
    for item in items:
        if "serial" in item.keywords:
            item.add_marker(skip)
