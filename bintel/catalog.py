"""Data layer: schemas, builtin loader, on-disk cache merge.

Lookup order on every query:
  1. user cache (~/.bintel/cache.json) -- populated by `bintel update`
  2. bundled builtin (./data/builtin.json) -- ships with the package

A cache hit shadows the builtin entry for the same name, so `bintel update`
gives you the freshest data from upstream while keeping the demo working
on a clean install with no network.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from importlib import resources
from pathlib import Path
from typing import Iterable, Optional


def _cache_dir() -> Path:
    """Resolve cache dir on each call so tests/users can override via env var."""
    override = os.environ.get("BINTEL_CACHE_DIR")
    return Path(override) if override else Path.home() / ".bintel"


def _cache_file() -> Path:
    return _cache_dir() / "cache.json"


@dataclass
class Function:
    name: str
    command: str = ""
    notes: str = ""


@dataclass
class Binary:
    name: str
    platform: str           # "windows" | "linux" | "macos" | "cross"
    summary: str = ""
    categories: list[str] = field(default_factory=list)
    attck: list[str] = field(default_factory=list)
    functions: list[Function] = field(default_factory=list)
    detection: str = ""
    resources: list[str] = field(default_factory=list)
    source: str = "builtin"      # "builtin" | "lolbas" | "gtfobins"

    @classmethod
    def from_dict(cls, d: dict, source: str = "builtin") -> "Binary":
        return cls(
            name=d.get("name", ""),
            platform=d.get("platform", ""),
            summary=d.get("summary", ""),
            categories=list(d.get("categories", []) or []),
            attck=list(d.get("attck", []) or []),
            functions=[
                Function(name=f.get("name", ""), command=f.get("command", ""), notes=f.get("notes", ""))
                for f in (d.get("functions", []) or [])
            ],
            detection=d.get("detection", ""),
            resources=list(d.get("resources", []) or []),
            source=source,
        )


@dataclass
class Catalog:
    binaries: dict[str, Binary] = field(default_factory=dict)  # keyed by lowercase name

    def __len__(self) -> int:
        return len(self.binaries)

    def get(self, name: str) -> Optional[Binary]:
        return self.binaries.get(name.lower())

    def add(self, b: Binary) -> None:
        self.binaries[b.name.lower()] = b

    def all(self) -> Iterable[Binary]:
        return self.binaries.values()


def _load_builtin() -> Catalog:
    """Load the bundled offline catalog from package resources."""
    catalog = Catalog()
    raw = resources.files("bintel.data").joinpath("builtin.json").read_text(encoding="utf-8")
    data = json.loads(raw)
    for entry in data.get("binaries", []):
        catalog.add(Binary.from_dict(entry, source="builtin"))
    return catalog


def _load_cache() -> Catalog:
    """Load the user's update cache. Empty catalog if missing or unreadable."""
    catalog = Catalog()
    cache_file = _cache_file()
    if not cache_file.exists():
        return catalog
    try:
        data = json.loads(cache_file.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return catalog
    for entry in data.get("binaries", []):
        catalog.add(Binary.from_dict(entry, source=entry.get("source", "lolbas")))
    return catalog


def load_catalog() -> Catalog:
    """Load builtin then layer cache on top (cache shadows builtin per-name)."""
    catalog = _load_builtin()
    cache = _load_cache()
    for b in cache.all():
        catalog.add(b)
    return catalog


def write_cache(binaries: Iterable[Binary]) -> int:
    """Persist a fetched set to the user cache. Returns count written."""
    cache_dir = _cache_dir()
    cache_file = _cache_file()
    cache_dir.mkdir(parents=True, exist_ok=True)
    payload = {
        "schema_version": 1,
        "binaries": [
            {
                "name": b.name,
                "platform": b.platform,
                "summary": b.summary,
                "categories": b.categories,
                "attck": b.attck,
                "functions": [{"name": f.name, "command": f.command, "notes": f.notes} for f in b.functions],
                "detection": b.detection,
                "resources": b.resources,
                "source": b.source,
            }
            for b in binaries
        ],
    }
    cache_file.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return len(payload["binaries"])


def cache_info() -> tuple[bool, int, Optional[str]]:
    """(exists, entry_count, mtime_iso)."""
    cache_file = _cache_file()
    if not cache_file.exists():
        return False, 0, None
    try:
        data = json.loads(cache_file.read_text(encoding="utf-8"))
        from datetime import datetime, timezone
        mtime = datetime.fromtimestamp(cache_file.stat().st_mtime, tz=timezone.utc).isoformat()
        return True, len(data.get("binaries", [])), mtime
    except (OSError, json.JSONDecodeError):
        return True, 0, None
