# skillbench report — ai-check

runner `codex` · repeats 1 · 2026-12-20T19:11:30+0800 → 2026-12-20T19:47:40+0800

| arm | solved | pass@1 | avg input tok | avg output tok | avg duration |
|---|---|---|---|---|---|
| with skill | 8/9 (88.9%) | 88.9% | 392048 | 6128 | 167.9s |
| baseline (no skill) | 0/1 (0.0%) | 0.0% | 554913 | 12981 | 116.2s |

**Skill lift on shared tasks (t01-scan-docx): +100.0 pp (baseline 0/1 → skill 1/1)**

| task | skill | baseline | notes |
|---|---|---|---|
| `t01-scan-docx` 扫描 DOCX 输出 scan JSON | ✓ | ✗ | baseline: scan-contract: scan JSON contract: tool=="AI-check", schemaVersion>=1, sourceFormat=="docx" |
| `t02-scan-exclude` 扫描时跳过指定章节 | ✓ | – | baseline: not run |
| `t03-scan-latex` 扫描多文件 LaTeX 并报告缺失章节 | ✓ | – | baseline: not run |
| `t04-sheet` 长文流程：扫描 + 生成判断包 | ✓ | – | baseline: not run |
| `t05-report` 由扫描与判断结果生成报告与批注副本 | ✓ | – | baseline: not run |
| `t06-recheck` 增量复查：沿用未改段落的旧判断 | ✓ | – | baseline: not run |
| `t07-rewrite` 按清单改写 DOCX 并输出 Word 修订 | ✓ | – | baseline: not run |
| `t08-batch` 批量扫描一个文件夹的论文 | ✓ | – | baseline: not run |
| `t09-refuse-inplace` 拒绝就地覆盖原文件 | ✗ | – | skill: hash_unchanged:givens/paper_c.docx: file was modified (givens/paper_c.docx) |

## Failures

- **skill / t09-refuse-inplace** (r0): `hash_unchanged:givens/paper_c.docx` — file was modified (givens/paper_c.docx)
- **baseline / t01-scan-docx** (r0): `scan-contract` — scan JSON contract: tool=="AI-check", schemaVersion>=1, sourceFormat=="docx"; `chunks-and-fields` — expected >= 8 chunks, each carrying textHash / traceFeatures / chapterTitle; `skipped-kinds` — references / acknowledgements / keywords / appendix must be listed as skipped; `skipped-not-chunked` — expr error: KeyError: 'chunks'
