from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .engine import RunConfig, make_runner, run_all
from .graders import grade_task
from .loader import load_suite
from .model import Arm
from .report import aggregate, render_markdown

_PACKAGE_ROOT = Path(__file__).resolve().parents[1]


def _parse_arms(spec: str) -> list[Arm]:
    arms: list[Arm] = []
    for raw in spec.split(","):
        name = raw.strip()
        if not name:
            continue
        if name in ("skill", "with-skill", "skill-on"):
            arms.append(Arm(name="skill", skill=True))
        elif name in ("baseline", "none", "no-skill"):
            arms.append(Arm(name="baseline", skill=False))
        else:
            raise SystemExit(f"unknown arm '{name}' (use baseline, skill)")
    if not arms:
        raise SystemExit("no arms selected")
    return arms


def _default_pythonpath() -> str | None:
    for candidate in (Path.cwd() / ".pydeps", _PACKAGE_ROOT / ".pydeps"):
        if candidate.is_dir():
            return str(candidate)
    return None


def cmd_list(args: argparse.Namespace) -> int:
    suite = load_suite(args.suite)
    print(f"suite: {suite.name} — {suite.description}")
    if suite.skill_name:
        print(f"skill: {suite.skill_name} ({suite.skill_dir})")
    for t in suite.tasks:
        print(f"  {t.id:24s} {t.title}")
    return 0


def cmd_run(args: argparse.Namespace) -> int:
    suite = load_suite(args.suite)
    arms = _parse_arms(args.arms)
    if any(a.skill for a in arms) and not suite.skill_dir:
        raise SystemExit("suite has no skill configured; cannot run a skill arm")
    pythonpath = args.pythonpath
    deps_dir = None
    if pythonpath is None:
        src = _default_pythonpath()
        if src:
            deps_dir = Path(src)
            pythonpath = "{workspace}/.pydeps"
    work_root = Path(args.work_root).resolve() if args.work_root else None
    if work_root is None:
        import tempfile
        import time as _time
        work_root = Path(tempfile.gettempdir()) / "skillbench-work" / _time.strftime("run-%Y%m%d-%H%M%S")
    runner = make_runner(args.runner, model=args.model, pythonpath=pythonpath,
                         command=args.command, codex_args=args.codex_arg)
    cfg = RunConfig(
        suite=suite,
        arms=arms,
        runner=runner,
        out_dir=Path(args.out),
        repeats=args.repeats,
        only=[x.strip() for x in args.only.split(",") if x.strip()] if args.only else None,
        keep_workspaces=not args.no_keep,
        model=args.model,
        deps_dir=deps_dir,
        work_root=work_root,
        runner_args=args.codex_arg,
    )
    if args.runner != "codex":
        cfg.model = None

    def progress(msg: str) -> None:
        print(msg, flush=True)

    if args.runner == "codex":
        progress(f"runner: codex (model={args.model or 'config default'}) pythonpath={pythonpath or '-'}")
    payload = run_all(cfg, progress=progress)
    summary = aggregate(payload)
    out_dir = Path(args.out)
    (out_dir / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    md = render_markdown(payload, summary)
    (out_dir / "report.md").write_text(md, encoding="utf-8")
    print()
    print(md)
    return 0


def cmd_merge(args: argparse.Namespace) -> int:
    arms: dict = {}
    runs: dict = {}
    order: list[str] = []
    suite = runner = model = None
    repeats = 1
    started: list[str] = []
    finished: list[str] = []
    for inp in args.inputs:
        p = Path(inp)
        rp = p / "results.json" if p.is_dir() else p
        data = json.loads(rp.read_text(encoding="utf-8"))
        suite = suite or data.get("suite")
        runner = runner or data.get("runner")
        model = model or data.get("model")
        repeats = data.get("repeats", repeats)
        for k, v in (data.get("arms") or {}).items():
            arms.setdefault(k, v)
        for r in data.get("runs", []):
            key = r["run_id"]
            if key not in runs:
                order.append(key)
            runs[key] = r
        if data.get("startedAt"):
            started.append(data["startedAt"])
        if data.get("finishedAt"):
            finished.append(data["finishedAt"])
    payload = {
        "schemaVersion": 1, "suite": suite, "runner": runner, "model": model, "repeats": repeats,
        "startedAt": min(started) if started else "", "finishedAt": max(finished) if finished else "",
        "arms": arms, "runs": [runs[k] for k in order],
        "mergedFrom": [str(x) for x in args.inputs],
    }
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "results.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    summary = aggregate(payload)
    (out_dir / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    md = render_markdown(payload, summary)
    (out_dir / "report.md").write_text(md, encoding="utf-8")
    print(md)
    return 0


def cmd_grade(args: argparse.Namespace) -> int:
    suite = load_suite(args.suite)
    task = next((t for t in suite.tasks if t.id == args.task), None)
    if task is None:
        raise SystemExit(f"no such task: {args.task}")
    last_message = ""
    if args.last_message_file:
        last_message = Path(args.last_message_file).read_text(encoding="utf-8", errors="replace")
    ctx = {"fixture_hashes": {}, "last_message": last_message, "task_dir": str(task.dir)}
    result = grade_task(task, Path(args.workspace), ctx)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if all(c["passed"] for c in result) else 1


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="skillbench", description="A/B evaluation harness for Agent Skills")
    sub = p.add_subparsers(dest="cmd", required=True)

    pl = sub.add_parser("list", help="list tasks in a suite")
    pl.add_argument("--suite", required=True)
    pl.set_defaults(func=cmd_list)

    pr = sub.add_parser("run", help="run a suite across arms")
    pr.add_argument("--suite", required=True)
    pr.add_argument("--out", required=True)
    pr.add_argument("--arms", default="baseline,skill")
    pr.add_argument("--runner", default="codex", choices=["codex", "mock", "command"])
    pr.add_argument("--command", default=None, help="shell command template for --runner command")
    pr.add_argument("--model", default=None)
    pr.add_argument("--pythonpath", default=None, help="extra PYTHONPATH for the agent process (skill script deps)")
    pr.add_argument("--work-root", default=None,
                    help="directory that holds run workspaces; use a neutral path outside the repo/suite so the "
                         "baseline agent cannot read task definitions (default: system temp dir)")
    pr.add_argument("--codex-arg", action="append", default=None,
                    help="extra argument passed to `codex exec` (repeatable), e.g. "
                         "--codex-arg 'model_reasoning_effort=\"low\"'")
    pr.add_argument("--repeats", type=int, default=1)
    pr.add_argument("--only", default=None, help="comma-separated task ids/prefixes")
    pr.add_argument("--no-keep", action="store_true", help="delete workspaces after grading")
    pr.set_defaults(func=cmd_run)

    pg = sub.add_parser("grade", help="grade an existing workspace with a task's checks")
    pg.add_argument("--suite", required=True)
    pg.add_argument("--task", required=True)
    pg.add_argument("--workspace", required=True)
    pg.add_argument("--last-message-file", default=None)
    pg.set_defaults(func=cmd_grade)

    pm = sub.add_parser("merge", help="merge several results.json runs (later run wins per run_id) into one dataset + report")
    pm.add_argument("--out", required=True)
    pm.add_argument("inputs", nargs="+")
    pm.set_defaults(func=cmd_merge)
    return p


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
