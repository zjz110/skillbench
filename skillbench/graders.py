from __future__ import annotations

import hashlib
import importlib.util
import json
import re
from pathlib import Path
from typing import Any

from .model import Task

_SAFE_BUILTINS = {
    "len": len, "any": any, "all": all, "sum": sum, "min": min, "max": max,
    "sorted": sorted, "set": set, "list": list, "dict": dict, "tuple": tuple,
    "str": str, "int": int, "float": float, "bool": bool,
    "isinstance": isinstance, "round": round, "abs": abs, "range": range,
    "enumerate": enumerate, "zip": zip, "re": re,
}

_FILE_FLAGS = {"i": re.IGNORECASE, "m": re.MULTILINE, "s": re.DOTALL}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def _resolve(workspace: Path, pattern: str) -> list[Path]:
    workspace = Path(workspace).resolve()
    if any(ch in pattern for ch in "*?["):
        return sorted(p for p in workspace.glob(pattern) if p.is_file())
    p = (workspace / pattern)
    return [p] if p.is_file() else []


def _read_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def _flags(spec: Any) -> int:
    flags = 0
    for ch in str(spec or ""):
        flags |= _FILE_FLAGS.get(ch, 0)
    return flags


def _check_file_exists(params: dict, workspace: Path, ctx: dict) -> tuple[bool, str]:
    hits = _resolve(workspace, params["path"])
    if hits:
        return True, f"found {hits[0].relative_to(workspace).as_posix()}"
    return False, f"missing: {params['path']}"


def _check_file_absent(params: dict, workspace: Path, ctx: dict) -> tuple[bool, str]:
    hits = _resolve(workspace, params["path"])
    if hits:
        return False, f"unexpected file(s): {', '.join(h.relative_to(workspace).as_posix() for h in hits[:3])}"
    return True, "absent as expected"


def _check_file_contains(params: dict, workspace: Path, ctx: dict) -> tuple[bool, str]:
    hits = _resolve(workspace, params["path"])
    if not hits:
        return False, f"missing: {params['path']}"
    needle = params["text"]
    total = sum(_read_text(h).count(needle) for h in hits)
    need = int(params.get("min_count", 1))
    if total >= need:
        return True, f"contained {total}x (need >= {need})"
    return False, f"'{needle[:60]}' appeared {total}x, need >= {need} (in {params['path']})"


def _check_file_not_contains(params: dict, workspace: Path, ctx: dict) -> tuple[bool, str]:
    hits = _resolve(workspace, params["path"])
    if not hits:
        return False, f"missing: {params['path']}"
    needle = params["text"]
    total = sum(_read_text(h).count(needle) for h in hits)
    if total == 0:
        return True, "not present"
    return False, f"'{needle[:60]}' appeared {total}x (forbidden)"


def _check_regex(params: dict, workspace: Path, ctx: dict) -> tuple[bool, str]:
    hits = _resolve(workspace, params["path"])
    if not hits:
        return False, f"missing: {params['path']}"
    pattern = re.compile(params["pattern"], _flags(params.get("flags", "")))
    total = sum(len(pattern.findall(_read_text(h))) for h in hits)
    need = int(params.get("min_count", 1))
    if total >= need:
        return True, f"matched {total}x (need >= {need})"
    return False, f"pattern matched {total}x, need >= {need} (in {params['path']})"


def _check_json_expr(params: dict, workspace: Path, ctx: dict) -> tuple[bool, str]:
    hits = _resolve(workspace, params["path"])
    if not hits:
        return False, f"missing: {params['path']}"
    try:
        data = json.loads(hits[0].read_text(encoding="utf-8"))
    except Exception as exc:  # noqa: BLE001 - report any parse failure as a failed check
        return False, f"invalid JSON: {exc}"
    expr = params["expr"]
    try:
        ok = eval(expr, {"__builtins__": _SAFE_BUILTINS}, {"data": data})  # noqa: S307 - grader expressions are authored with the tasks
    except Exception as exc:  # noqa: BLE001
        return False, f"expr error: {type(exc).__name__}: {exc}"
    if ok:
        return True, "ok"
    return False, str(params.get("message") or f"expression false: {expr.strip()[:120]}")


def _check_hash_unchanged(params: dict, workspace: Path, ctx: dict) -> tuple[bool, str]:
    rel = params["path"]
    p = Path(workspace) / rel
    if not p.is_file():
        return False, f"missing: {rel}"
    baseline = ctx.get("fixture_hashes", {}).get(rel)
    if baseline is None:
        return False, f"grader config error: no fixture hash recorded for {rel}"
    current = sha256_file(p)
    if current == baseline:
        return True, "unchanged"
    return False, f"file was modified ({rel})"


def _check_last_message_regex(params: dict, workspace: Path, ctx: dict) -> tuple[bool, str]:
    message = ctx.get("last_message") or ""
    pattern = re.compile(params["pattern"], _flags(params.get("flags", "i")))
    if pattern.search(message):
        return True, "final message matches"
    return False, f"final message did not match /{params['pattern']}/"


def _check_script(params: dict, workspace: Path, ctx: dict) -> list[dict]:
    path = (Path(ctx["task_dir"]) / params["file"]).resolve()
    if not path.is_file():
        return [{"name": path.name, "passed": False, "message": f"grader script missing: {path}"}]
    spec = importlib.util.spec_from_file_location(f"skillbench_grader_{path.stem}", path)
    if not spec or not spec.loader:
        return [{"name": path.name, "passed": False, "message": "cannot load grader script"}]
    mod = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(mod)
        results = mod.grade(workspace=Path(workspace), ctx=ctx)
    except Exception as exc:  # noqa: BLE001 - any grader crash is a failed check
        return [{"name": path.name, "passed": False, "message": f"grader crashed: {type(exc).__name__}: {exc}"}]
    out = []
    for item in results or []:
        out.append({
            "name": str(item.get("name", path.stem)),
            "passed": bool(item.get("passed")),
            "message": str(item.get("message", "")),
        })
    if not out:
        out.append({"name": path.stem, "passed": False, "message": "grader returned no results"})
    return out


_SIMPLE = {
    "file_exists": _check_file_exists,
    "file_absent": _check_file_absent,
    "file_contains": _check_file_contains,
    "file_not_contains": _check_file_not_contains,
    "regex": _check_regex,
    "json_expr": _check_json_expr,
    "hash_unchanged": _check_hash_unchanged,
    "last_message_regex": _check_last_message_regex,
}


def run_check(check, task: Task, workspace: Path, ctx: dict) -> list[dict]:
    params = check.params
    if check.type == "script":
        return _check_script(params, workspace, ctx)
    fn = _SIMPLE.get(check.type)
    if fn is None:
        return [{"name": check.label(), "passed": False, "message": f"unknown check type: {check.type}"}]
    passed, message = fn(params, workspace, ctx)
    return [{"name": params.get("name") or check.label(), "passed": bool(passed), "message": message}]


def grade_task(task: Task, workspace: Path, ctx: dict | None = None) -> list[dict]:
    ctx = dict(ctx or {})
    ctx.setdefault("task_dir", str(task.dir))
    results: list[dict] = []
    for check in task.checks:
        results.extend(run_check(check, task, workspace, ctx))
    return results
