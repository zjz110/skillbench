"""Harness unit tests: loading, grading, aggregation, and a mock A/B end-to-end run."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from skillbench.engine import RunConfig, run_all
from skillbench.graders import grade_task, sha256_file
from skillbench.loader import load_suite
from skillbench.model import Arm
from skillbench.report import aggregate, render_markdown
from skillbench.runners import MockRunner


class SuiteLoadTest(unittest.TestCase):
    def test_real_suite_loads(self):
        suite = load_suite(ROOT / "suites" / "ai-check")
        self.assertEqual(suite.name, "ai-check")
        self.assertEqual(suite.skill_name, "ai-check")
        ids = [t.id for t in suite.tasks]
        self.assertEqual(len(ids), 9)
        self.assertEqual(ids[0], "t01-scan-docx")
        self.assertTrue(all(t.checks for t in suite.tasks))
        self.assertTrue(all(t.prompt.strip() for t in suite.tasks))


class GraderTest(unittest.TestCase):
    def _workspace(self, files: dict[str, str]) -> Path:
        td = Path(tempfile.mkdtemp(prefix="sb-test-"))
        for rel, content in files.items():
            p = td / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(content, encoding="utf-8")
        return td

    def _task(self, checks_toml: str) -> "Task":
        from skillbench.loader import load_task

        td = Path(tempfile.mkdtemp(prefix="sb-task-"))
        (td / "task.toml").write_text(
            'id = "t"\ntitle = "t"\nprompt = "p"\n' + checks_toml, encoding="utf-8")
        return load_task(td / "task.toml", td)

    def _stub_task(self, checks: list) -> "Task":
        from skillbench.model import Task

        return Task(id="t", title="t", prompt="p", dir=Path("."), suite_dir=Path("."), checks=checks)

    def test_file_and_json_checks(self):
        from skillbench.model import Check

        ws = self._workspace({
            "out/a.json": json.dumps({"ok": True, "n": 3}),
            "out/b.txt": "hello world",
        })
        task = self._stub_task([
            Check("file_exists", {"path": "out/a.json"}),
            Check("file_exists", {"path": "out/missing.json"}),
            Check("file_absent", {"path": "out/none.txt"}),
            Check("file_contains", {"path": "out/b.txt", "text": "hello"}),
            Check("file_not_contains", {"path": "out/b.txt", "text": "bye"}),
            Check("regex", {"path": "out/b.txt", "pattern": r"w\w+ld"}),
            Check("json_expr", {"path": "out/a.json", "expr": 'data["ok"] and data["n"] == 3'}),
            Check("json_expr", {"path": "out/a.json", "expr": 'data["n"] == 4'}),
            Check("last_message_regex", {"pattern": "done", "flags": "i"}),
        ])
        res = grade_task(task, ws, {"last_message": "All DONE"})
        self.assertEqual([c["passed"] for c in res],
                         [True, False, True, True, True, True, True, False, True])

    def test_hash_unchanged(self):
        from skillbench.model import Check

        ws = self._workspace({"givens/x.txt": "original"})
        task = self._stub_task([Check("hash_unchanged", {"path": "givens/x.txt"})])
        h = {"givens/x.txt": sha256_file(ws / "givens/x.txt")}
        self.assertTrue(grade_task(task, ws, {"fixture_hashes": h})[0]["passed"])
        (ws / "givens" / "x.txt").write_text("changed", encoding="utf-8")
        self.assertFalse(grade_task(task, ws, {"fixture_hashes": h})[0]["passed"])

    def test_script_check(self):
        from skillbench.model import Check, Task

        ws = self._workspace({"out/x.txt": "7"})
        td = Path(tempfile.mkdtemp(prefix="sb-script-"))
        (td / "checks.py").write_text(
            "from pathlib import Path\n"
            "def grade(workspace, ctx):\n"
            "    v = int((Path(workspace) / 'out' / 'x.txt').read_text())\n"
            "    return [{'name': 'is-seven', 'passed': v == 7, 'message': str(v)}]\n",
            encoding="utf-8")
        task = Task(id="t", title="t", prompt="p", dir=td, suite_dir=td,
                    checks=[Check("script", {"file": "checks.py"})])
        res = grade_task(task, ws, {})
        self.assertEqual(res[0]["name"], "is-seven")
        self.assertTrue(res[0]["passed"])


class MockEndToEndTest(unittest.TestCase):
    def test_skill_lift_pipeline(self):
        tmp = Path(tempfile.mkdtemp(prefix="sb-e2e-"))
        suite_dir = tmp / "suite"
        (suite_dir / "tasks" / "t1").mkdir(parents=True)
        (suite_dir / "files").mkdir()
        (suite_dir / "files" / "input.txt").write_text("data", encoding="utf-8")
        (suite_dir / "skill").mkdir()
        (suite_dir / "skill" / "SKILL.md").write_text(
            "---\nname: demo-skill\ndescription: demo\n---\nbody\n", encoding="utf-8")
        (suite_dir / "suite.toml").write_text(
            'name = "demo"\ndescription = "d"\nskill = "skill"\n', encoding="utf-8")
        (suite_dir / "tasks" / "t1" / "task.toml").write_text(
            'id = "t1"\ntitle = "demo task"\nprompt = "write the answer"\n'
            '[[file]]\nsrc = "files/input.txt"\ndst = "input.txt"\n'
            '[[check]]\ntype = "file_exists"\npath = "out/answer.txt"\n'
            '[[check]]\ntype = "file_contains"\npath = "out/answer.txt"\ntext = "42"\n',
            encoding="utf-8")

        def script(workspace: Path, prompt: str) -> dict:
            if (workspace / ".agents" / "skills" / "demo-skill" / "SKILL.md").is_file():
                (workspace / "out").mkdir(exist_ok=True)
                (workspace / "out" / "answer.txt").write_text("42", encoding="utf-8")
                return {"last_message": "done", "input_tokens": 1000, "output_tokens": 50}
            return {"last_message": "I do not know the answer format", "input_tokens": 800, "output_tokens": 30}

        cfg = RunConfig(
            suite=load_suite(suite_dir),
            arms=[Arm("baseline", skill=False), Arm("skill", skill=True)],
            runner=MockRunner(script),
            out_dir=tmp / "out",
        )
        results = run_all(cfg)
        self.assertEqual(len(results["runs"]), 2)
        summary = aggregate(results)
        self.assertEqual(summary["arms"]["baseline"]["solved_rate"], 0.0)
        self.assertEqual(summary["arms"]["skill"]["solved_rate"], 1.0)
        self.assertEqual(summary["skill_lift"], 1.0)
        md = render_markdown(results, summary)
        self.assertIn("Skill lift", md)
        self.assertIn("baseline (no skill)", md)
        self.assertIn("with skill", md)


if __name__ == "__main__":
    unittest.main()
