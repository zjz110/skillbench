from __future__ import annotations

import json
import os
import shutil
import signal
import subprocess
import time
from pathlib import Path
from typing import Callable

from .model import RunRecord


def _kill_tree(proc: subprocess.Popen) -> None:
    if os.name == "nt":
        subprocess.run(
            ["taskkill", "/F", "/T", "/PID", str(proc.pid)],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False,
        )
    else:
        try:
            os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
        except OSError:
            proc.kill()


def _parse_codex_events(events_path: Path) -> dict:
    usage: dict[str, int] = {}
    commands = 0
    last_agent_message = ""
    errors: list[str] = []
    if not events_path.is_file():
        return {"usage": usage, "commands": 0, "last_agent_message": "", "errors": errors}
    for line in events_path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            ev = json.loads(line)
        except json.JSONDecodeError:
            continue
        etype = ev.get("type")
        if etype == "turn.completed":
            for k, v in (ev.get("usage") or {}).items():
                if isinstance(v, int):
                    usage[k] = usage.get(k, 0) + v
        elif etype == "item.completed":
            item = ev.get("item") or {}
            if item.get("type") == "command_execution":
                commands += 1
            elif item.get("type") == "agent_message":
                last_agent_message = item.get("text") or last_agent_message
            elif item.get("type") == "error":
                errors.append(str(item.get("message", "")))
    return {"usage": usage, "commands": commands, "last_agent_message": last_agent_message, "errors": errors}


class CodexRunner:
    """Runs a task with `codex exec` against a fresh workspace.

    The skill arm works through codex's native skill discovery: skills copied to
    <workspace>/.agents/skills/<name>/ are visible to the agent by description.
    """

    name = "codex"

    def __init__(self, model: str | None = None, pythonpath: str | None = None,
                 executable: str = "codex", extra_args: list[str] | None = None):
        self.model = model
        self.pythonpath = pythonpath
        if not Path(executable).is_file():
            resolved = shutil.which(executable)
            if resolved:
                executable = resolved
        self.executable = executable
        self.extra_args = list(extra_args or [])

    def run(self, workspace: Path, prompt: str, log_dir: Path, timeout_s: int) -> RunRecord:
        workspace = Path(workspace).resolve()
        log_dir = Path(log_dir).resolve()
        log_dir.mkdir(parents=True, exist_ok=True)
        events_path = log_dir / "events.jsonl"
        stderr_path = log_dir / "stderr.log"
        last_message_path = log_dir / "last_message.txt"

        cmd = [
            self.executable, "exec",
            "--skip-git-repo-check", "--json", "--ephemeral",
            "-C", str(workspace), "-s", "workspace-write",
            "-o", str(last_message_path),
        ]
        if self.model:
            cmd += ["-m", self.model]
        cmd += self.extra_args
        cmd.append(prompt)

        env = os.environ.copy()
        env["PYTHONIOENCODING"] = "utf-8"
        pythonpath = (self.pythonpath or "").replace("{workspace}", str(workspace))
        if pythonpath:
            existing = env.get("PYTHONPATH", "")
            env["PYTHONPATH"] = pythonpath + (os.pathsep + existing if existing else "")

        popen_kwargs: dict = {}
        if os.name == "nt":
            popen_kwargs["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP
        else:
            popen_kwargs["start_new_session"] = True

        started = time.monotonic()
        timed_out = False
        exit_code: int | None = None
        error: str | None = None
        with open(events_path, "wb") as out_f, open(stderr_path, "wb") as err_f:
            try:
                proc = subprocess.Popen(cmd, cwd=str(workspace), stdout=out_f, stderr=err_f,
                                        env=env, **popen_kwargs)
            except OSError as exc:
                return RunRecord(
                    run_id="", task_id="", arm="", repeat=0,
                    duration_s=time.monotonic() - started, error=f"failed to launch {self.executable}: {exc}",
                    events_path=str(events_path), stderr_path=str(stderr_path),
                )
            try:
                exit_code = proc.wait(timeout=timeout_s)
            except subprocess.TimeoutExpired:
                timed_out = True
                _kill_tree(proc)
                try:
                    proc.wait(timeout=15)
                except subprocess.TimeoutExpired:
                    error = "process did not exit after kill"
        duration_s = time.monotonic() - started

        parsed = _parse_codex_events(events_path)
        last_message = ""
        if last_message_path.is_file():
            last_message = last_message_path.read_text(encoding="utf-8", errors="replace").strip()
        if not last_message:
            last_message = parsed["last_agent_message"].strip()
        if timed_out:
            error = error or f"timeout after {timeout_s}s"
        elif exit_code not in (0, None) and not error:
            stderr_tail = stderr_path.read_text(encoding="utf-8", errors="replace").strip()[-400:]
            error = f"exit code {exit_code}" + (f": {stderr_tail}" if stderr_tail else "")

        usage = parsed["usage"]
        return RunRecord(
            run_id="", task_id="", arm="", repeat=0,
            duration_s=round(duration_s, 2),
            input_tokens=usage.get("input_tokens"),
            cached_input_tokens=usage.get("cached_input_tokens"),
            output_tokens=usage.get("output_tokens"),
            reasoning_output_tokens=usage.get("reasoning_output_tokens"),
            commands=parsed["commands"],
            timed_out=timed_out,
            exit_code=exit_code,
            error=error,
            last_message=last_message,
            events_path=str(events_path),
            stderr_path=str(stderr_path),
            last_message_path=str(last_message_path),
        )


class MockRunner:
    """Deterministic runner for harness tests: calls a callback instead of a model."""

    name = "mock"

    def __init__(self, script: Callable[[Path, str], dict] | None = None):
        self.script = script

    def run(self, workspace: Path, prompt: str, log_dir: Path, timeout_s: int) -> RunRecord:
        log_dir.mkdir(parents=True, exist_ok=True)
        started = time.monotonic()
        result = self.script(workspace, prompt) if self.script else {}
        result = result or {}
        return RunRecord(
            run_id="", task_id="", arm="", repeat=0,
            duration_s=round(time.monotonic() - started, 3),
            input_tokens=result.get("input_tokens", 100),
            output_tokens=result.get("output_tokens", 10),
            commands=result.get("commands", 0),
            exit_code=result.get("exit_code", 0),
            error=result.get("error"),
            last_message=result.get("last_message", ""),
        )


class CommandRunner:
    """Generic adapter: run any shell command with SKILLBENCH_PROMPT / SKILLBENCH_WORKSPACE."""

    name = "command"

    def __init__(self, command: str):
        self.command = command

    def run(self, workspace: Path, prompt: str, log_dir: Path, timeout_s: int) -> RunRecord:
        log_dir.mkdir(parents=True, exist_ok=True)
        stdout_path = log_dir / "stdout.log"
        stderr_path = log_dir / "stderr.log"
        env = os.environ.copy()
        env["SKILLBENCH_PROMPT"] = prompt
        env["SKILLBENCH_WORKSPACE"] = str(workspace)
        env["PYTHONIOENCODING"] = "utf-8"
        started = time.monotonic()
        timed_out = False
        exit_code: int | None = None
        with open(stdout_path, "wb") as out_f, open(stderr_path, "wb") as err_f:
            proc = subprocess.Popen(self.command, shell=True, cwd=str(workspace), env=env,
                                    stdout=out_f, stderr=err_f)
            try:
                exit_code = proc.wait(timeout=timeout_s)
            except subprocess.TimeoutExpired:
                timed_out = True
                _kill_tree(proc)
                try:
                    proc.wait(timeout=15)
                except subprocess.TimeoutExpired:
                    pass
        duration_s = time.monotonic() - started
        last_message = stdout_path.read_text(encoding="utf-8", errors="replace").strip()[-4000:]
        error = f"timeout after {timeout_s}s" if timed_out else (None if exit_code == 0 else f"exit code {exit_code}")
        return RunRecord(
            run_id="", task_id="", arm="", repeat=0,
            duration_s=round(duration_s, 2), timed_out=timed_out, exit_code=exit_code,
            error=error, last_message=last_message,
            events_path=str(stdout_path), stderr_path=str(stderr_path),
        )
