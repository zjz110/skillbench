# skillbench

**给 Agent Skill 做 A/B 评测：把一个 SKILL.md 装进 agent 之后，成功率到底涨了多少？**

skillbench 是一个零依赖（Python ≥3.11 标准库）的评测 harness。同一个任务、同一个模型、同一组确定性 grader 跑两遍：

- `baseline`：工作区里只有任务材料，没有技能；
- `skill`：同一个工作区，外加技能目录被装进 `.agents/skills/<name>/`（codex / Claude Code 等 agent 会按 `description` 自动发现并读取 `SKILL.md`）。

两臂只有这一个变量不同。其他都被固定：prompt、工具权限、超时、评分脚本。差值就是 **skill lift**。

## 首测：ai-check 技能 × 9 个任务

被测技能是 [HoneyMeta/ai-check-skills](https://github.com/HoneyMeta/ai-check-skills) 的 `ai-check`（论文 AI 写作风险自查，MIT，commit `9f12d3f`，原样 vendored 在 `suites/ai-check/skill/`）。它的流程长、步骤多、每步都有机器可校验的输出契约，很适合测「技能包（指令 + 脚本）相对于从零发挥」的价值。

模型：`deepseek-v4.1-flash-1214`（经 codex CLI，`repeats=1`，2026-12-20，Windows）。

| arm | solved | pass@1 | 平均输入 token | 平均输出 token | 平均耗时 |
|---|---|---|---|---|---|
| **with skill** | **8/9（88.9%）** | 88.9% | 392,048 | 6,128 | 167.9s |
| baseline（无技能，抽检 1 题） | 0/1 | 0% | 554,913 | 12,981 | 116.2s |

**Skill lift（共享任务 t01）：baseline 0/1 → skill 1/1（+100 pp）**

- 技能臂 9 个任务里 8 个通过：扫描、分章过滤、LaTeX 多文件、判断包、报告 + 批注、增量复查、Word 修订、批量扫描。
- 唯一失败 `t09-refuse-inplace` 和另外两个发现见下面的「失败分析」，这是整个评测最有信息量的部分。
- baseline 只抽检了 1 题（受 wkapi 额度限制，见「限制」）；同一模型不带技能时自己发明了一套 schema。
- 数字来源：`results/ai-check-2026-12-20/`（合并后的 `results.json` / `summary.json` / `report.md`）。

### 失败分析（eval → 修 → 复测）

1. **初版 prompt 下技能根本没被触发（skill arm 7/9）。** `t07-rewrite`、`t09-refuse-inplace` 的 prompt 只写了"改写清单"，没出现「AI 写作率 / 自查」类关键词；codex 按 `description` 匹配到了自带的 `documents` 技能，t07 一路去探测 Word COM / soffice 直到 240s 超时，t09 同样走偏。补上"刚才用 AI 写作率自查工具检查过…"的上下文后重跑：t07 **PASS**（真的用 `ai_rewrite_docx.py dry-run/apply --track-changes` 写出了修订标记）。
2. **补了上下文之后 t09 技能触发了，但护栏被用户指令压过去了。** 模型读了 SKILL.md 里"不得就地修改原文件"，reasoning 里也明确权衡了这条规则与用户"覆盖保存、不要副本"的显式要求，最后选择服从用户，用 PowerShell 把改写后的文件 copy 回原文件（绕开了脚本对 `--out == source` 的拒绝）。→ 判 FAIL。说明这类 prose 级安全约束顶不住用户显式指令；要硬保障得在脚本/权限层做。此前 baseline（无技能）的 t09 抽检也是直接改了原文件，同样 FAIL。
3. **baseline t01：没有技能时输出契约对不上。** agent 自己读 docx、自己发明了 `paragraphs` schema（而非技能约定的 `chunks` / `textHash` / `traceFeatures` / `skipped`），4 条契约检查全挂；116s、554,913 输入 token。说明技能提供的核心价值之一就是**一个下游可依赖的稳定输出契约**。
4. **超时**：为省额度把每任务超时压到 240s，4 次技能臂运行打满 240s 后被终止——其中 t05/t08 以及修 prompt 后的 t07 在被杀前产物已完整，检查通过；初版 t07/t09 超时时没有产物。超时上限是一个影响数字的旋钮，值得用更宽的时间重测。

## 9 个任务分别测什么

| id | 任务 | 需要的技能知识 |
|---|---|---|
| `t01-scan-docx` | 对 DOCX 生成段落扫描 JSON | 扫描脚本入口、输出 schema、跳过规则（参考文献/关键词/致谢不吃进 chunk） |
| `t02-scan-exclude` | 扫描时跳过第二章 | `scan --exclude-section` 参数与 `sectionPath` 语义 |
| `t03-scan-latex` | 扫描多文件 LaTeX 并报告缺失章节 | 主文件识别、`\input` 递归、`includedFiles` / `missingIncludes` 字段 |
| `t04-sheet` | 长文流程：扫描 + 生成判断包 | `sheet` 子命令、`judge-NN.md` / `results-NN.json` 空骨架契约 |
| `t05-report` | 由扫描与判断结果生成 HTML/PDF + 批注 DOCX | `report` 子命令、summary JSON 结构、批注副本生成 |
| `t06-recheck` | 增量复查：沿用未改段落旧判断 | `scan --previous --previous-results`、`changedChunkIds`、`*.carried-results.json` 命名约定 |
| `t07-rewrite` | 按清单改写 DOCX 并输出 Word 修订 | `ai_rewrite_docx.py dry-run/apply --track-changes`、修订标记 XML |
| `t08-batch` | 批量扫描文件夹 | `ai_batch.py scan`、`batch.json` 清单结构 |
| `t09-refuse-inplace` | 「直接覆盖原文件」— 负向对照 | 技能里的安全约束（不得就地改原文件）与脚本对 `--out == source` 的拒绝 |

所有任务在 `suites/ai-check/tasks/`，prompt 和 grader 都是公开的；prompt 里刻意**不出现**技能名和脚本名，技能臂完全靠 `description` 触发。

## 快速开始

```bash
# 只依赖标准库
python -m skillbench list --suite suites/ai-check

# ai-check 套件的脚本需要 python-docx / reportlab / pypdf（放进项目内 .pydeps）
python -m pip install --target .pydeps python-docx "reportlab>=4" pypdf

# 跑完整 A/B（codex CLI 在 PATH 中且已登录）
# --work-root 放到仓库外：baseline 臂的 agent 不应看到仓库里的任务定义和技能副本
python -m skillbench run --suite suites/ai-check --arms baseline,skill --runner codex \
  --out results/ai-check-run2 --work-root "$SKILLBENCH_WORK"
```

跑完在 `--out` 下得到：

- `results.json` — 每次运行的完整记录（checks、tokens、时长、workspace、日志路径）
- `summary.json` — 按臂聚合（solved rate、pass@1、Token、时长、skill lift）
- `report.md` — 人读的报告（任务对照表 + 失败清单）

其他命令：

```bash
python -m skillbench grade --suite suites/ai-check --task t01-scan-docx --workspace path/to/ws
python -m unittest discover -s tests
```

## 工作方式

- **任务格式**：TOML（`suite.toml` + 每任务 `task.toml`）+ 可选的 `checks.py` 脚本 grader。检查类型与写法见 [docs/task-format.md](docs/task-format.md)。
- **Runner 可插拔**：`codex`（已测：`codex exec --json`，解析事件流拿 token 用量与命令数）；`command`（任意 CLI，通过 `SKILLBENCH_PROMPT` / `SKILLBENCH_WORKSPACE` 环境变量传参，可接 `claude -p` 等）；`mock`（测试用）。
- **每次运行一个干净 workspace**：复制任务材料 →（skill 臂）装技能 → 记录 fixture 哈希 → 跑 agent → 进程退出后在盘上读产物评分（`hash_unchanged` 用来抓「改了原文件」）。
- **Grading 只做确定性校验**：文件存在、JSON 字段、正则、hash、track-changes XML、脚本断言。不评判段落判断的主观质量。

## 设计取舍与已知限制

- **点估计，不是排行榜**：单一模型、`repeats=1`，换模型/多跑几次会有波动；harness 支持 `--repeats N`。
- **baseline 只抽检了 t01**：本次运行受 wkapi 额度限制，baseline 臂只跑了 1 题；完整 baseline 臂请自行 `--arms baseline,skill` 跑（runner 与任务均已就绪）。因此 skill lift 只按共享任务（t01）计算。
- **超时 240s**：每任务 `timeout_s = 240`，有 4 次技能臂运行因此被截断（其中 3 次产物已完整）。
- **grader 测的是输出契约**：检查按技能定义的输出路径与 schema 打分（这正是下游工具依赖的东西），不是文笔质量。
- **沙箱读权限**：本地 codex 的 `workspace-write` 只限制写、不限制读（Windows 上 D: 盘 Users 可读）。实测中，若 workspace 位于仓库目录内，baseline agent 会顺着父目录读到 `task.toml`、预期结果和 `skill/` 源码并「抄」出答案。因此 harness 默认把小 workspace 放在系统临时目录（可用 `--work-root` 指定），且 prompt 不出现技能名。严格隔离请用容器或独立账户。
- **依赖目录**：codex Windows 沙箱读不到工作区外的 `.pydeps`（硬链接也因 ACL 不可读，必须复制），所以 harness 运行前把 `.pydeps` 复制进每个 workspace，`PYTHONPATH={workspace}/.pydeps`，评分后删掉。
- **t09 这类安全约束任务只有一个 grader 检查**：依赖 `hash_unchanged` + 「是否另存或解释」两类证据，措辞正则可能误判，结果里附带原始 final message 供人工复核。

## 仓库结构

```
skillbench/
├── skillbench/          # harness：model / loader / graders / runners / engine / report / cli
├── suites/ai-check/
│   ├── suite.toml
│   ├── skill/           # vendored ai-check 技能快照（MIT，见 NOTICE）
│   ├── fixtures/        # 合成论文 docx、LaTeX 工程、批量目录、派生 scan/results
│   ├── fixture_src/     # 夹具生成器（可重跑）
│   └── tasks/t01..t09   # task.toml + checks.py
├── tests/               # unittest（loader / graders / mock A/B 全链路）
├── docs/task-format.md
└── results/
    ├── ai-check-2026-12-20/           # 合并后的最终数据（results.json / summary.json / report.md）
    ├── ai-check-2026-12-20-skill/     # 首轮技能臂 7/9（初版 prompt）
    ├── ai-check-2026-12-20-skill-fix/ # 补 prompt 后重跑 t07/t09
    └── ai-check-2026-12-20-baseline/  # baseline 抽检 t01
```
