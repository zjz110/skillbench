# skillbench report — ai-check

runner `codex` · repeats 1 · 2026-12-20T19:45:43+0800 → 2026-12-20T19:47:40+0800

| arm | solved | pass@1 | avg input tok | avg output tok | avg duration |
|---|---|---|---|---|---|
| baseline (no skill) | 0/1 (0.0%) | 0.0% | 554913 | 12981 | 116.2s |

| task | baseline | notes |
|---|---|---|
| `t01-scan-docx` 扫描 DOCX 输出 scan JSON | ✗ | baseline: scan-contract: scan JSON contract: tool=="AI-check", schemaVersion>=1, sourceFormat=="docx" |

## Failures

- **baseline / t01-scan-docx** (r0): `scan-contract` — scan JSON contract: tool=="AI-check", schemaVersion>=1, sourceFormat=="docx"; `chunks-and-fields` — expected >= 8 chunks, each carrying textHash / traceFeatures / chapterTitle; `skipped-kinds` — references / acknowledgements / keywords / appendix must be listed as skipped; `skipped-not-chunked` — expr error: KeyError: 'chunks'
