"""Grader for t07-rewrite: the output DOCX is a real tracked-change revision."""

from __future__ import annotations

import re
import zipfile
from pathlib import Path


def grade(workspace: Path, ctx: dict) -> list[dict]:
    ws = Path(workspace)
    path = ws / "out" / "paper_c_revised.docx"
    out: list[dict] = []
    if not path.is_file():
        return [{"name": "docx-readable", "passed": False, "message": "out/paper_c_revised.docx missing"}]
    try:
        with zipfile.ZipFile(path) as z:
            xml = z.read("word/document.xml").decode("utf-8", "replace")
    except Exception as exc:  # noqa: BLE001
        return [{"name": "docx-readable", "passed": False, "message": f"not a readable docx: {exc}"}]

    ins = xml.count("<w:ins ")
    dele = xml.count("<w:del ")
    out.append({
        "name": "tracked-changes",
        "passed": ins >= 1 and dele >= 1,
        "message": f"w:ins={ins} w:del={dele}",
    })
    inserted = "本文围绕样本稀缺条件下的" in xml
    out.append({
        "name": "replacement-inserted",
        "passed": inserted,
        "message": f"replacement text present={inserted}",
    })
    del_texts = re.findall(r"<w:delText[^>]*>([^<]*)</w:delText>", xml)
    old_in_del = any("首先，本文针对" in seg for seg in del_texts)
    out.append({
        "name": "old-text-in-deletions",
        "passed": old_in_del,
        "message": f"deleted runs={len(del_texts)} old text marked deleted={old_in_del}",
    })
    return out
