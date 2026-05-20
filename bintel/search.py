"""Search, lookup, and listing primitives over a Catalog."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Optional

from .catalog import Binary, Catalog


@dataclass
class SearchHit:
    binary: Binary
    matched_fields: list[str]


def lookup(catalog: Catalog, name: str) -> Optional[Binary]:
    """Exact lookup by binary name (case-insensitive). Also tolerates trailing extensions."""
    direct = catalog.get(name)
    if direct:
        return direct
    # 'powershell' should match 'powershell.exe' too
    target = name.lower().rstrip(".")
    for b in catalog.all():
        stem = b.name.lower().rsplit(".", 1)[0]
        if stem == target:
            return b
    return None


def search(
    catalog: Catalog,
    query: str,
    platform: Optional[str] = None,
    attck: Optional[str] = None,
) -> list[SearchHit]:
    """Substring search across name, summary, categories, function names+notes."""
    q = query.lower().strip()
    plat = platform.lower() if platform else None
    attck_prefix = attck.upper() if attck else None

    hits: list[SearchHit] = []
    for b in catalog.all():
        if plat and b.platform != plat:
            continue
        if attck_prefix and not any(t.upper().startswith(attck_prefix) for t in b.attck):
            continue

        matched: list[str] = []
        if q:
            if q in b.name.lower():
                matched.append("name")
            if q in (b.summary or "").lower():
                matched.append("summary")
            if any(q in c.lower() for c in b.categories):
                matched.append("category")
            if any(q in (f.name or "").lower() or q in (f.notes or "").lower() for f in b.functions):
                matched.append("function")
            if not matched:
                continue
        hits.append(SearchHit(binary=b, matched_fields=matched or ["filter"]))

    # Stable, deterministic order: exact-name match first, then by name
    def sort_key(h: SearchHit) -> tuple[int, str]:
        rank = 0 if q and h.binary.name.lower() == q else 1
        return rank, h.binary.name.lower()

    hits.sort(key=sort_key)
    return hits


def list_all(
    catalog: Catalog,
    platform: Optional[str] = None,
    attck: Optional[str] = None,
) -> list[Binary]:
    """Return every binary in the catalog, with optional filters."""
    plat = platform.lower() if platform else None
    attck_prefix = attck.upper() if attck else None
    out: list[Binary] = []
    for b in catalog.all():
        if plat and b.platform != plat:
            continue
        if attck_prefix and not any(t.upper().startswith(attck_prefix) for t in b.attck):
            continue
        out.append(b)
    out.sort(key=lambda b: (b.platform, b.name.lower()))
    return out
