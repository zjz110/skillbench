from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass
class Check:
    type: str
    params: dict[str, Any] = field(default_factory=dict)

    def label(self) -> str:
        return str(self.params.get("name") or f"{self.type}:{self.params.get('path', self.params.get('expr', ''))}")


@dataclass
class FileCopy:
    src: str
    dst: str


@dataclass
class Task:
    id: str
    title: str
    prompt: str
    dir: Path
    suite_dir: Path
    checks: list[Check]
    files: list[FileCopy] = field(default_factory=list)
    timeout_s: int = 300
    notes: str = ""


@dataclass
class Suite:
    name: str
    dir: Path
    description: str
    skill_dir: Path | None
    skill_name: str | None
    tasks: list[Task]


@dataclass
class Arm:
    name: str
    skill: bool

    @property
    def label(self) -> str:
        return "with skill" if self.skill else "no skill"


@dataclass
class RunRecord:
    run_id: str
    task_id: str
    arm: str
    repeat: int
    passed: bool = False
    checks: list[dict[str, Any]] = field(default_factory=list)
    duration_s: float = 0.0
    input_tokens: int | None = None
    cached_input_tokens: int | None = None
    output_tokens: int | None = None
    reasoning_output_tokens: int | None = None
    commands: int | None = None
    timed_out: bool = False
    exit_code: int | None = None
    error: str | None = None
    last_message: str = ""
    workspace: str = ""
    events_path: str = ""
    stderr_path: str = ""
    last_message_path: str = ""

    def to_dict(self) -> dict[str, Any]:
        return dict(self.__dict__)
