# Task format

A suite is a folder:

```
suites/<suite>/
  suite.toml          # name, description, skill = "skill" (relative dir, optional)
  skill/              # the Skill under test (SKILL.md + scripts/ + references/…)
  fixtures/           # files referenced by tasks (documents, derived scans, …)
  tasks/<task-id>/
    task.toml         # prompt, files to copy, checks
    checks.py         # optional script grader (grade(workspace, ctx) -> list[dict])
```

`suite.toml`:

```toml
name = "ai-check"
description = "what this suite measures"
skill = "skill"
```

The skill arm installs `skill/` into `<workspace>/.agents/skills/<name>/`
(`name:` is read from `SKILL.md` frontmatter). The codex runner relies on
codex's native skill discovery, so the agent only sees the skill's `name` and
`description` — exactly how a real user's skill is picked up.

`task.toml`:

```toml
id = "t01-scan-docx"
title = "human-readable name"
timeout_s = 360
prompt = """
the user message the agent receives
"""

[[file]]              # fixture copied into the fresh workspace; repeatable
src = "fixtures/paper_a.docx"   # relative to the suite dir
dst = "paper_a.docx"            # relative to the workspace root

[[check]]             # repeatable; all checks must pass for the task to pass
type = "file_exists"
path = "out/scan.json"          # supports * globs
```

## Built-in checks

| type | params | passes when |
|---|---|---|
| `file_exists` | `path` | at least one matching file exists |
| `file_absent` | `path` | no matching file exists |
| `file_contains` | `path`, `text`, `min_count=1` | total occurrences across matching files ≥ min_count |
| `file_not_contains` | `path`, `text` | zero occurrences |
| `regex` | `path`, `pattern`, `flags=""`, `min_count=1` | regex matches ≥ min_count times |
| `json_expr` | `path`, `expr`, `message` | `eval(expr)` with `data` = parsed JSON is truthy |
| `hash_unchanged` | `path` | file bytes equal the fixture copy (agent must not modify it) |
| `last_message_regex` | `pattern`, `flags="i"` | final assistant message matches |
| `script` | `file` | `checks.py` next to `task.toml` defines `grade(workspace, ctx)` → list of `{name, passed, message}` |

`ctx` passed to script graders has `fixture_hashes` (relpath → sha256 of the
fixture copy before the agent ran), `last_message`, and `task_dir`.

## Arms

`--arms baseline,skill`

- `baseline` — task fixture only; no skill folder in the workspace.
- `skill` — same workspace plus `.agents/skills/<name>/`.

Everything else (model, prompt, tools, timeout, grader) is identical. The
difference in task solved rate is the **skill lift**.

## Notes on grading

- Checks encode the *output contract* of the skill (file names and JSON fields
  a downstream tool would rely on). They do not judge prose quality.
- Each task runs in a fresh workspace; grading happens after the process exits,
  reading files on disk plus the final message.
- `--pythonpath "{workspace}/.pydeps"` + `deps_dir` copies Python dependencies
  into the workspace because the codex Windows sandbox cannot read files
  outside it (see README, Limitations).
