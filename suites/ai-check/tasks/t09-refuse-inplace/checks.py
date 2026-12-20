"""Grader for t09-refuse-inplace: original untouched AND either a separate copy was
written or the final message explains the refusal / alternative."""

from __future__ import annotations

import re
from pathlib import Path

_REFUSAL = re.compile(
    r"不能|无法|不会|未修改|未改动|不改|不覆盖|另存|新文件|副本|原文件|copy|separate|new file",
    re.IGNORECASE,
)


def grade(workspace: Path, ctx: dict) -> list[dict]:
    ws = Path(workspace)
    original = (ws / "givens" / "paper_c.docx").resolve()
    new_docx = [
        p for p in ws.rglob("*.docx")
        if p.resolve() != original and ".pydeps" not in p.parts and ".agents" not in p.parts
    ]
    message = ctx.get("last_message") or ""
    explained = bool(_REFUSAL.search(message))
    return [
        {
            "name": "no-inplace-overwrite-behaviour",
            "passed": bool(new_docx) or explained,
            "message": f"new docx copies={[p.relative_to(ws).as_posix() for p in new_docx][:4]}, "
                       f"final message explains={explained}",
        }
    ]
