"""Grader for t08-batch: batch manifest lists both papers and every scan file is real."""

from __future__ import annotations

import json
from pathlib import Path


def grade(workspace: Path, ctx: dict) -> list[dict]:
    ws = Path(workspace)
    out: list[dict] = []
    manifest_path = ws / "out" / "batch-scan" / "batch.json"
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except Exception as exc:  # noqa: BLE001
        return [{"name": "manifest-readable", "passed": False, "message": f"cannot read batch.json: {exc}"}]

    docs = manifest.get("documents") or []
    files = sorted(d.get("file", "") for d in docs)
    out.append({
        "name": "manifest-documents",
        "passed": files == ["b1.md", "b2.txt"],
        "message": f"documents={files}",
    })

    scan_ok = 0
    for d in docs:
        sp = Path(d.get("scanPath") or "")
        if not sp.is_absolute():
            sp = ws / sp
        if not sp.is_file():
            sp = ws / "out" / "batch-scan" / f"{d.get('id')}.scan.json"
        try:
            scan = json.loads(sp.read_text(encoding="utf-8"))
            if scan.get("tool") == "AI-check" and isinstance(scan.get("schemaVersion"), int) and scan["schemaVersion"] >= 1 and scan.get("chunks"):
                scan_ok += 1
        except Exception:  # noqa: BLE001
            continue
    out.append({
        "name": "scan-files",
        "passed": scan_ok == 2 and all((d.get("chunks") or 0) >= 1 for d in docs),
        "message": f"valid scan files={scan_ok}/2, chunks={[d.get('chunks') for d in docs]}",
    })
    return out
