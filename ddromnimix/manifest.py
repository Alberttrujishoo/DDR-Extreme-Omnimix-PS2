"""Manifiesto de canciones objetivo y utilidades de planificacion."""
from __future__ import annotations

import json
from pathlib import Path


def load_manifest(path):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    base = data.get("base", {})
    songs = data.get("songs", [])
    return data, base, songs


def summarize(manifest_path):
    data, base, songs = load_manifest(manifest_path)
    by_origin = {}
    by_status = {}
    for s in songs:
        by_origin[s.get("origin", "?")] = by_origin.get(s.get("origin", "?"), 0) + 1
        by_status[s.get("status", "pendiente")] = by_status.get(s.get("status", "pendiente"), 0) + 1
    return dict(
        base=base, total=len(songs), by_origin=by_origin,
        by_status=by_status, optional=data.get("optional", []),
        raw=data,
    )
