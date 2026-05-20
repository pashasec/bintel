"""Fetch and normalize the live LOLBAS + GTFOBins catalogs.

We rely on the project's published API/raw data instead of scraping HTML.

  LOLBAS  -> https://lolbas-project.github.io/api/lolbas.json  (single JSON)
  GTFOBins-> https://gtfobins.github.io/gtfobins.json          (single JSON,
             same payload that powers the site's client-side search)

Both endpoints are stable and deliberately public for tooling.
"""

from __future__ import annotations

import re
from typing import Iterable

import requests

from .catalog import Binary, Function


LOLBAS_URL = "https://lolbas-project.github.io/api/lolbas.json"
# gtfobins.github.io 301s to gtfobins.org; api.json is the search payload.
GTFOBINS_URL = "https://gtfobins.org/api.json"

HTTP_TIMEOUT = 30.0
USER_AGENT = "bintel/0.1 (+https://github.com/pashasec/bintel)"


def _http_get_json(url: str) -> object:
    r = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=HTTP_TIMEOUT)
    r.raise_for_status()
    return r.json()


# ---- LOLBAS normalization ---------------------------------------------------

def _lolbas_normalize(entries: list[dict]) -> list[Binary]:
    out: list[Binary] = []
    for e in entries:
        name = e.get("Name", "")
        if not name:
            continue
        description = e.get("Description", "") or ""
        commands = e.get("Commands", []) or []
        functions: list[Function] = []
        categories: set[str] = set()
        attck: set[str] = set()
        for c in commands:
            cat = c.get("Category", "")
            if cat:
                categories.add(cat)
            mitre = c.get("MitreID", "")
            if mitre:
                # MitreID often comes as "T1218.014" or "T1218" -- store as-is
                attck.add(mitre)
            functions.append(
                Function(
                    name=cat or c.get("Name", "") or "abuse",
                    command=(c.get("Command", "") or "").strip(),
                    notes=(c.get("Description", "") or "").strip(),
                )
            )
        detect = ""
        det_list = e.get("Detection", []) or []
        if det_list and isinstance(det_list, list):
            # Detection is a list of {IOC, ...} dicts. Glue together the human bits.
            detect = "; ".join(
                str(d.get("IOC", "") or d.get("Description", "")).strip()
                for d in det_list
                if isinstance(d, dict)
            ).strip("; ")
        resources: list[str] = []
        for r in e.get("Resources", []) or []:
            if isinstance(r, dict):
                link = r.get("Link", "")
                if link:
                    resources.append(link)
            elif isinstance(r, str):
                resources.append(r)
        out.append(
            Binary(
                name=name,
                platform="windows",
                summary=description.strip(),
                categories=sorted(categories),
                attck=sorted(attck),
                functions=functions,
                detection=detect,
                resources=resources,
                source="lolbas",
            )
        )
    return out


# ---- GTFOBins normalization -------------------------------------------------

# GTFOBins api.json shape:
#   {
#     "functions":   { "<fn_key>": {"label": "...", "mitre": "T..."} },   # function-type metadata
#     "contexts":    { ... },                                              # context metadata
#     "executables": {
#       "<name>": {
#         "functions": {
#           "<fn_key>": [ {"code": "...", "contexts": {...}, "description": "..."} ]
#         }
#       }
#     }
#   }
# We iterate `executables` and use `functions[<fn_key>].label/mitre` to enrich each entry.

def _gtfobins_normalize(payload: dict) -> list[Binary]:
    # Some callers/tests still pass the "flat" {binary: {functions: ...}} shape.
    # Detect and adapt.
    if payload and "executables" in payload and "functions" in payload:
        fn_meta: dict[str, dict] = payload.get("functions") or {}
        executables: dict = payload.get("executables") or {}
    else:
        fn_meta = {}
        executables = payload or {}

    def label_for(key: str) -> str:
        meta = fn_meta.get(key)
        if isinstance(meta, dict):
            return meta.get("label") or key
        return key

    def attck_for(key: str) -> list[str]:
        meta = fn_meta.get(key)
        if not isinstance(meta, dict):
            return []
        raw = meta.get("mitre")
        if isinstance(raw, list):
            return [str(x) for x in raw if x]
        if isinstance(raw, str) and raw:
            return [raw]
        return []

    out: list[Binary] = []
    for name, body in executables.items():
        if not isinstance(body, dict):
            continue
        fns = (body.get("functions") or {})
        functions: list[Function] = []
        categories: set[str] = set()
        attck: set[str] = set()
        for fn_key, entries in fns.items():
            label = label_for(fn_key)
            categories.add(label)
            for m in attck_for(fn_key):
                attck.add(m)
            if not isinstance(entries, list):
                continue
            for ent in entries:
                if not isinstance(ent, dict):
                    continue
                cmd = (ent.get("code") or "").strip()
                desc = (ent.get("description") or "").strip()
                functions.append(Function(name=label, command=cmd, notes=desc))
        out.append(
            Binary(
                name=name,
                platform="linux",
                summary=f"GTFOBins entry: {name}.",
                categories=sorted(categories),
                attck=sorted(attck),
                functions=functions,
                detection="",
                resources=[f"https://gtfobins.org/gtfobins/{name}/"],
                source="gtfobins",
            )
        )
    return out


# ---- Top-level fetch --------------------------------------------------------

def fetch_lolbas() -> list[Binary]:
    payload = _http_get_json(LOLBAS_URL)
    if not isinstance(payload, list):
        raise RuntimeError(f"LOLBAS JSON had unexpected shape: {type(payload).__name__}")
    return _lolbas_normalize(payload)


def fetch_gtfobins() -> list[Binary]:
    payload = _http_get_json(GTFOBINS_URL)
    if not isinstance(payload, dict):
        raise RuntimeError(f"GTFOBins JSON had unexpected shape: {type(payload).__name__}")
    return _gtfobins_normalize(payload)


def fetch_all() -> tuple[list[Binary], list[str]]:
    """Fetch both catalogs. Returns (binaries, source_errors).

    A failure in one source does not prevent the other from being cached.
    """
    binaries: list[Binary] = []
    errors: list[str] = []
    try:
        binaries.extend(fetch_lolbas())
    except (requests.RequestException, RuntimeError, ValueError) as e:
        errors.append(f"LOLBAS fetch failed: {e}")
    try:
        binaries.extend(fetch_gtfobins())
    except (requests.RequestException, RuntimeError, ValueError) as e:
        errors.append(f"GTFOBins fetch failed: {e}")
    return binaries, errors
