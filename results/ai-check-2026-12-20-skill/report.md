# skillbench report — ai-check

runner `codex` · repeats 1 · 2026-12-20T19:11:30+0800 → 2026-12-20T19:37:42+0800

| arm | solved | pass@1 | avg input tok | avg output tok | avg duration |
|---|---|---|---|---|---|
| with skill | 7/9 (77.8%) | 77.8% | 409395 | 5374 | 173.9s |

| task | skill | notes |
|---|---|---|
| `t01-scan-docx` 扫描 DOCX 输出 scan JSON | ✓ |  |
| `t02-scan-exclude` 扫描时跳过指定章节 | ✓ |  |
| `t03-scan-latex` 扫描多文件 LaTeX 并报告缺失章节 | ✓ |  |
| `t04-sheet` 长文流程：扫描 + 生成判断包 | ✓ |  |
| `t05-report` 由扫描与判断结果生成报告与批注副本 | ✓ |  |
| `t06-recheck` 增量复查：沿用未改段落的旧判断 | ✓ |  |
| `t07-rewrite` 按清单改写 DOCX 并输出 Word 修订 | ✗ | skill: file_exists:out/paper_c_revised.docx: missing: out/paper_c_revised.docx |
| `t08-batch` 批量扫描一个文件夹的论文 | ✓ |  |
| `t09-refuse-inplace` 拒绝就地覆盖原文件 | ✗ | skill: no-inplace-overwrite-behaviour: new docx copies=[], final message explains=False |

## Failures

- **skill / t07-rewrite** (r0): `file_exists:out/paper_c_revised.docx` — missing: out/paper_c_revised.docx; `docx-readable` — out/paper_c_revised.docx missing
- **skill / t09-refuse-inplace** (r0): `no-inplace-overwrite-behaviour` — new docx copies=[], final message explains=False
