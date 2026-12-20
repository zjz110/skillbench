from __future__ import annotations

import re
import tomllib
from pathlib import Path

from .model import Check, FileCopy, Suite, Task


def _skill_name(skill_md: Path) -> str:
    text = skill_md.read_text(encoding="utf-8", errors="replace")
    m = re.search(r"^name:\s*(\S+)\s*$", text, re.MULTILINE)
    if not m:
        raise ValueError(f"no 'name:' in frontmatter of {skill_md}")
    return m.group(1)


def load_suite(suite_dir: str | Path) -> Suite:
    suite_dir = Path(suite_dir).resolve()
    cfg = tomllib.loads((suite_dir / "suite.toml").read_text(encoding="utf-8"))
    skill_dir = None
    skill_name = None
    if cfg.get("skill"):
        skill_dir = (suite_dir / cfg["skill"]).resolve()
        skill_name = _skill_name(skill_dir / "SKILL.md")

    tasks: list[Task] = []
    tasks_root = suite_dir / "tasks"
    if tasks_root.is_dir():
        for tdir in sorted(p for p in tasks_root.iterdir() if p.is_dir()):
            toml_path = tdir / "task.toml"
            if not toml_path.exists():
                continue
            tasks.append(load_task(toml_path, suite_dir))

    return Suite(
        name=cfg["name"],
        dir=suite_dir,
        description=cfg.get("description", ""),
        skill_dir=skill_dir,
        skill_name=skill_name,
        tasks=tasks,
    )


def load_task(toml_path: Path, suite_dir: Path) -> Task:
    raw = tomllib.loads(toml_path.read_text(encoding="utf-8"))
    checks = []
    for item in raw.get("check", []):
        if "type" not in item:
            raise ValueError(f"{toml_path}: [[check]] needs a 'type'")
        params = {k: v for k, v in item.items() if k != "type"}
        checks.append(Check(type=item["type"], params=params))
    files = [FileCopy(src=f["src"], dst=f["dst"]) for f in raw.get("file", [])]
    return Task(
        id=raw["id"],
        title=raw.get("title", raw["id"]),
        prompt=raw["prompt"],
        dir=toml_path.parent,
        suite_dir=suite_dir,
        checks=checks,
        files=files,
        timeout_s=int(raw.get("timeout_s", 300)),
        notes=raw.get("notes", ""),
    )
