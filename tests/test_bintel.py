"""Smoke tests against the bundled offline catalog."""

from __future__ import annotations

import json

from bintel.catalog import Binary, Function, load_catalog
from bintel.fetch import _gtfobins_normalize, _lolbas_normalize
from bintel.search import list_all, lookup, search


def test_builtin_catalog_loads():
    cat = load_catalog()
    assert len(cat) >= 15
    # spot-check a Windows entry
    assert cat.get("wmic.exe") is not None
    # spot-check a Linux entry
    assert cat.get("bash") is not None


def test_lookup_tolerates_missing_extension():
    cat = load_catalog()
    assert lookup(cat, "powershell") is not None  # builtin is 'powershell.exe'
    assert lookup(cat, "WMIC.EXE") is not None    # case-insensitive


def test_lookup_returns_none_for_unknown():
    cat = load_catalog()
    assert lookup(cat, "definitely-not-a-real-binary") is None


def test_search_substring_in_summary():
    cat = load_catalog()
    hits = search(cat, "downloader")
    assert any(h.binary.name == "certutil.exe" for h in hits)


def test_search_platform_filter():
    cat = load_catalog()
    linux_hits = search(cat, "", platform="linux")
    assert linux_hits
    assert all(h.binary.platform == "linux" for h in linux_hits)


def test_search_attck_filter():
    cat = load_catalog()
    hits = search(cat, "", attck="T1218")
    assert hits
    assert all(any(t.startswith("T1218") for t in h.binary.attck) for h in hits)


def test_list_all_sorted():
    cat = load_catalog()
    bins = list_all(cat)
    assert len(bins) == len(cat)
    # platform then name
    keys = [(b.platform, b.name.lower()) for b in bins]
    assert keys == sorted(keys)


def test_lolbas_normalize_minimal():
    payload = [{
        "Name": "Test.exe",
        "Description": "Demo description.",
        "Commands": [
            {"Command": "Test.exe /run", "Description": "Run something.", "Category": "Execution",
             "MitreID": "T1218.999"}
        ],
        "Detection": [{"IOC": "Test.exe with /run"}],
        "Resources": [{"Link": "https://example.test/"}],
    }]
    out = _lolbas_normalize(payload)
    assert len(out) == 1
    b = out[0]
    assert b.name == "Test.exe"
    assert b.platform == "windows"
    assert "Execution" in b.categories
    assert "T1218.999" in b.attck
    assert b.functions and b.functions[0].command == "Test.exe /run"
    assert b.source == "lolbas"


def test_gtfobins_normalize_minimal():
    payload = {
        "fakebin": {
            "functions": {
                "shell": [{"code": "fakebin -p", "description": "Spawn shell."}],
                "sudo": [{"code": "sudo fakebin -p"}],
            }
        }
    }
    out = _gtfobins_normalize(payload)
    assert len(out) == 1
    b = out[0]
    assert b.name == "fakebin"
    assert b.platform == "linux"
    assert any("shell" in c.lower() for c in b.categories)
    assert b.source == "gtfobins"
