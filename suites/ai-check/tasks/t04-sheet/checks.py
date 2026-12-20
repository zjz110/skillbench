"""Grader for t04-sheet: judging pack + unfilled results skeleton match the scan."""

from __future__ import annotations

import json
from pathlib import Path


def grade(workspace: Path, ctx: dict) -> list[dict]:
    ws = Path(workspace)
    out: list[dict] = []
    scan_path = ws / "out" / "scan.json"
    pack_md = ws / "out" / "packs" / "judge-01.md"
    pack_json = ws / "out" / "packs" / "results-01.json"

    try:
        scan = json.loads(scan_path.read_text(encoding="utf-8"))
        chunk_ids = [c["chunkId"] for c in scan["chunks"]]
    except Exception as exc:  # noqa: BLE001
        return [{"name": "scan-readable", "passed": False, "message": f"cannot read scan: {exc}"}]

    try:
        skeleton = json.loads(pack_json.read_text(encoding="utf-8"))
        rows = skeleton.get("results", [])
        skel_ids = [r.get("chunkId") for r in rows]
        all_empty = bool(rows) and all(r.get("aigcValue") is None for r in rows)
        out.append({
            "name": "results-skeleton",
            "passed": skel_ids == chunk_ids and all_empty and len(rows) == len(chunk_ids),
            "message": f"{len(rows)} entries, ids match={skel_ids == chunk_ids}, all null={all_empty}",
        })
    except Exception as exc:  # noqa: BLE001
        out.append({"name": "results-skeleton", "passed": False, "message": f"cannot read results-01.json: {exc}"})

    try:
        md = pack_md.read_text(encoding="utf-8")
        has_first = (chunk_ids[0] if chunk_ids else "chunk-0001") in md
        has_last = (chunk_ids[-1] if chunk_ids else "chunk-0021") in md
        out.append({
            "name": "judge-pack-content",
            "passed": has_first and has_last and len(md) > 500,
            "message": f"len={len(md)}, first={has_first}, last={has_last}",
        })
    except Exception as exc:  # noqa: BLE001
        out.append({"name": "judge-pack-content", "passed": False, "message": f"cannot read judge-01.md: {exc}"})

    return out
