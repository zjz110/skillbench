from __future__ import annotations

import json

import shutil
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .graders import grade_task, sha256_file
from .model import Arm, RunRecord, Suite, Task
from .runners import CodexRunner, CommandRunner, MockRunner


@dataclass
class RunConfig:
    suite: Suite
    arms: list[Arm]
    runner: Any
    out_dir: Path
    repeats: int = 1
    only: list[str] | None = None
    keep_workspaces: bool = True
    model: str | None = None
    deps_dir: Path | None = None
    work_root: Path | None = None
    runner_args: list[str] | None = None


def install_deps(src_dir: Path, workspace: Path) -> None:
    """Make python packages readable inside the agent sandbox.

    The codex Windows sandbox restricts reads outside the workspace, so the
    suite's script dependencies are copied to <ws>/.pydeps (a real copy, not a
    hard link: the copy inherits the workspace ACL); the runner's PYTHONPATH
    points there via the {workspace} placeholder.
    """
    dst_root = workspace / ".pydeps"
    if dst_root.exists():
        shutil.rmtree(dst_root)
    shutil.copytree(
        src_dir, dst_root,
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "bin", "pip", "pip-*"),
    )


def _copy_skill(suite: Suite, workspace: Path) -> None:
    assert suite.skill_dir and suite.skill_name
    dst = workspace / ".agents" / "skills" / suite.skill_name
    shutil.copytree(
        suite.skill_dir, dst,
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc", ".git", ".venv"),
    )


def materialize(task: Task, workspace: Path) -> None:
    """Copy the task's fixture files into a fresh workspace and return nothing.

    File hashes are taken from the copied files so hash_unchanged checks compare
    against exactly what the agent started with.
    """
    workspace.mkdir(parents=True, exist_ok=True)
    for fc in task.files:
        src = (task.suite_dir / fc.src).resolve()
        dst = workspace / fc.dst
        if src.is_dir():
            shutil.copytree(src, dst, dirs_exist_ok=True)
        else:
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)


def fixture_hashes(workspace: Path, task: Task) -> dict[str, str]:
    hashes: dict[str, str] = {}
    for fc in task.files:
        target = workspace / fc.dst
        if target.is_dir():
            for p in sorted(target.rglob("*")):
                if p.is_file():
                    hashes[p.relative_to(workspace).as_posix()] = sha256_file(p)
        elif target.is_file():
            hashes[fc.dst] = sha256_file(target)
    return hashes


def selected_tasks(suite: Suite, only: list[str] | None) -> list[Task]:
    if not only:
        return list(suite.tasks)
    wanted = set(only)
    return [t for t in suite.tasks if t.id in wanted or any(t.id.startswith(w) for w in wanted)]


def run_all(cfg: RunConfig, progress=None) -> dict[str, Any]:
    suite = cfg.suite
    tasks = selected_tasks(suite, cfg.only)
    cfg.out_dir = Path(cfg.out_dir).resolve()
    cfg.out_dir.mkdir(parents=True, exist_ok=True)
    work_root = Path(cfg.work_root).resolve() if cfg.work_root else (cfg.out_dir / "workspaces").resolve()
    work_root.mkdir(parents=True, exist_ok=True)
    logs_root = cfg.out_dir / "logs"
    results_path = cfg.out_dir / "results.json"

    started_at = time.strftime("%Y-%m-%dT%H:%M:%S%z")
    payload: dict[str, Any] = {
        "schemaVersion": 1,
        "suite": suite.name,
        "runner": getattr(cfg.runner, "name", type(cfg.runner).__name__),
        "runnerArgs": cfg.runner_args,
        "model": cfg.model,
        "repeats": cfg.repeats,
        "startedAt": started_at,
        "arms": {a.name: {"skill": a.skill} for a in cfg.arms},
        "runs": [],
    }

    plan = [(arm, task, r) for arm in cfg.arms for task in tasks for r in range(cfg.repeats)]
    total = len(plan)
    for idx, (arm, task, repeat) in enumerate(plan, 1):
        run_id = f"{task.id}__{arm.name}__r{repeat}"
        workspace = (work_root / run_id).resolve()
        if workspace.exists():
            shutil.rmtree(workspace)
        materialize(task, workspace)
        if cfg.deps_dir:
            install_deps(cfg.deps_dir, workspace)
        hashes = fixture_hashes(workspace, task)
        if arm.skill:
            _copy_skill(suite, workspace)

        log_dir = logs_root / run_id
        if log_dir.exists():
            shutil.rmtree(log_dir)

        if progress:
            progress(f"[{idx}/{total}] {run_id} running...")
        rec: RunRecord = cfg.runner.run(workspace, task.prompt, log_dir, task.timeout_s)
        rec.run_id = run_id
        rec.task_id = task.id
        rec.arm = arm.name
        rec.repeat = repeat
        rec.workspace = str(workspace)

        ctx = {
            "fixture_hashes": hashes,
            "last_message": rec.last_message,
            "task_dir": str(task.dir),
        }
        checks = grade_task(task, workspace, ctx)
        rec.checks = checks
        rec.passed = bool(checks) and all(c["passed"] for c in checks)

        f = rec.to_dict()
        f["title"] = task.title
        payload["runs"].append(f)
        results_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

        if progress:
            status = "PASS" if rec.passed else "FAIL"
            tok = rec.input_tokens if rec.input_tokens is not None else "-"
            progress(f"[{idx}/{total}] {run_id} {status} ({rec.duration_s}s, in={tok})")

        shutil.rmtree(workspace / ".pydeps", ignore_errors=True)
        if not cfg.keep_workspaces:
            shutil.rmtree(workspace, ignore_errors=True)

    payload["finishedAt"] = time.strftime("%Y-%m-%dT%H:%M:%S%z")
    results_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return payload


def make_runner(kind: str, model: str | None = None, pythonpath: str | None = None,
                command: str | None = None, codex_args: list[str] | None = None) -> Any:
    if kind == "codex":
        return CodexRunner(model=model, pythonpath=pythonpath, extra_args=codex_args)
    if kind == "command":
        if not command:
            raise SystemExit("--runner command needs --command")
        return CommandRunner(command)
    if kind == "mock":
        return MockRunner()
    raise SystemExit(f"unknown runner: {kind}")
