"""Grader for t06-recheck: changedChunkIds, carried results, and new text actually scanned."""

from __future__ import annotations

import json
from pathlib import Path


def _expected(task_dir: Path) -> dict:
    suite_dir = task_dir.parents[1]
    exp = suite_dir / "fixtures" / "derived" / "recheck_expected.json"
    return json.loads(exp.read_text(encoding="utf-8"))


def grade(workspace: Path, ctx: dict) -> list[dict]:
    ws = Path(workspace)
    task_dir = Path(ctx["task_dir"])
    exp = _expected(task_dir)
    out: list[dict] = []

    scan2_path = ws / "out" / "scan2.json"
    try:
        scan2 = json.loads(scan2_path.read_text(encoding="utf-8"))
    except Exception as exc:  # noqa: BLE001
        return [{"name": "scan2-readable", "passed": False, "message": f"cannot read out/scan2.json: {exc}"}]

    recheck = scan2.get("recheck") or {}
    changed = list(recheck.get("changedChunkIds") or [])
    out.append({
        "name": "changed-chunk-ids",
        "passed": changed == exp["changedChunkIds"],
        "message": f"changedChunkIds={changed}, expected={exp['changedChunkIds']}",
    })
    new_text_ok = any("ResNet-18 等常用骨干网络" in c.get("text", "") for c in scan2.get("chunks", []))
    out.append({
        "name": "new-version-scanned",
        "passed": new_text_ok and len(scan2.get("chunks", [])) == 9,
        "message": f"chunks={len(scan2.get('chunks', []))}, new text present={new_text_ok}",
    })

    carried_files = sorted((ws / "out").glob("*carried*results*.json"))
    if not carried_files:
        carried_files = sorted(ws.glob("**/*carried*results*.json"))
    if not carried_files:
        out.append({"name": "carried-results", "passed": False, "message": "no *carried*results*.json found"})
        return out
    try:
        carried = json.loads(carried_files[0].read_text(encoding="utf-8"))
        rows = carried.get("results") or []
        ids = [r.get("chunkId") for r in rows]
        values_kept = any(r.get("chunkId") == "chunk-0001" and abs(float(r.get("aigcValue", -1)) - 0.78) < 1e-6 for r in rows)
        out.append({
            "name": "carried-results",
            "passed": sorted(ids) == sorted(exp["unchangedChunkIds"]) and len(ids) == 8 and values_kept,
            "message": f"file={carried_files[0].name} ids={len(ids)} old-values-kept={values_kept}",
        })
    except Exception as exc:  # noqa: BLE001
        out.append({"name": "carried-results", "passed": False, "message": f"unreadable carried results: {exc}"})
    return out
