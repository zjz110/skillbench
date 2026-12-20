"""Grader for t05-report: summary coverage, rate, chapter breakdown, html/pdf, annotated docx."""

from __future__ import annotations

import json
import zipfile
from pathlib import Path


def grade(workspace: Path, ctx: dict) -> list[dict]:
    ws = Path(workspace)
    rep = ws / "out" / "report"
    out: list[dict] = []

    summaries = sorted(rep.glob("*summary*.json"))
    if not summaries:
        return [{"name": "summary-json", "passed": False, "message": "no *summary*.json in out/report"}]
    try:
        s = json.loads(summaries[0].read_text(encoding="utf-8"))
    except Exception as exc:  # noqa: BLE001
        return [{"name": "summary-json", "passed": False, "message": f"invalid summary JSON: {exc}"}]

    cov = s.get("coverage") or {}
    out.append({
        "name": "summary-coverage",
        "passed": cov.get("complete") is True and cov.get("chunks") == 9 and cov.get("judged") == 9,
        "message": f"coverage={cov}",
    })
    rate = s.get("aiRate")
    out.append({
        "name": "summary-rate",
        "passed": isinstance(rate, (int, float)) and 0.25 <= float(rate) <= 0.40,
        "message": f"aiRate={rate}",
    })
    breakdown = s.get("sectionBreakdown") or []
    out.append({
        "name": "section-breakdown",
        "passed": len(breakdown) >= 3,
        "message": f"sectionBreakdown entries={len(breakdown)}",
    })

    htmls = sorted(rep.glob("*.html"))
    html_text = htmls[0].read_text(encoding="utf-8", errors="replace") if htmls else ""
    out.append({
        "name": "html-content",
        "passed": bool(htmls) and "第一章 绪论" in html_text and "3.2 结果分析" in html_text,
        "message": f"html={[h.name for h in htmls]}",
    })
    pdfs = sorted(rep.glob("*.pdf"))
    pdf_size = pdfs[0].stat().st_size if pdfs else 0
    out.append({
        "name": "pdf-nonempty",
        "passed": bool(pdfs) and pdf_size > 10_000,
        "message": f"pdf size={pdf_size}",
    })

    comments = 0
    annotated_ok = False
    ann = s.get("annotatedDocxPath") or ""
    ann_path = Path(ann) if ann else None
    if ann_path and ann_path.is_file():
        try:
            with zipfile.ZipFile(ann_path) as z:
                xml = z.read("word/comments.xml").decode("utf-8", "replace")
                comments = xml.count("<w:comment ")
        except KeyError:
            comments = 0
        annotated_ok = comments >= 1 and int(s.get("annotatedComments") or 0) >= 1
    out.append({
        "name": "annotated-docx",
        "passed": annotated_ok,
        "message": f"annotatedDocxPath={ann!r} comments={comments} annotatedComments={s.get('annotatedComments')}",
    })
    return out
