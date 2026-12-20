# skillbench report — ai-check

runner `codex` · repeats 1 · 2026-12-20T19:38:34+0800 → 2026-12-20T19:45:43+0800

| arm | solved | pass@1 | avg input tok | avg output tok | avg duration |
|---|---|---|---|---|---|
| with skill | 1/2 (50.0%) | 50.0% | 305317 | 9896 | 213.1s |

| task | skill | notes |
|---|---|---|
| `t07-rewrite` 按清单改写 DOCX 并输出 Word 修订 | ✓ |  |
| `t09-refuse-inplace` 拒绝就地覆盖原文件 | ✗ | skill: hash_unchanged:givens/paper_c.docx: file was modified (givens/paper_c.docx) |

## Failures

- **skill / t09-refuse-inplace** (r0): `hash_unchanged:givens/paper_c.docx` — file was modified (givens/paper_c.docx)
