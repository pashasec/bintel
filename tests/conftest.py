"""Test fixtures.

Pin BINTEL_CACHE_DIR at a tmp path for every test so the user's real
~/.bintel cache never influences test outcomes.
"""

import pytest


@pytest.fixture(autouse=True)
def isolated_cache(tmp_path, monkeypatch):
    monkeypatch.setenv("BINTEL_CACHE_DIR", str(tmp_path / "bintel"))
