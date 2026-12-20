from __future__ import annotations

from typing import Any


def _arm_stats(results: dict, arm: str) -> dict[str, Any]:
    runs = [r for r in results["runs"] if r["arm"] == arm]
    task_ids = sorted({r["task_id"] for r in runs})
    by_task: dict[str, list[dict]] = {t: [r for r in runs if r["task_id"] == t] for t in task_ids}
    solved = [t for t, rs in by_task.items() if rs and all(r["passed"] for r in rs)]
    any_pass = [t for t, rs in by_task.items() if any(r["passed"] for r in rs)]
    run_passed = sum(1 for r in runs if r["passed"])
    inputs = [r["input_tokens"] for r in runs if r.get("input_tokens") is not None]
    outputs = [r["output_tokens"] for r in runs if r.get("output_tokens") is not None]
    durations = [r["duration_s"] for r in runs if r.get("duration_s") is not None]
    return {
        "runs": len(runs),
        "runs_passed": run_passed,
        "pass_at_1": round(run_passed / len(runs), 4) if runs else 0.0,
        "tasks": len(task_ids),
        "solved_tasks": solved,
        "solved_rate": round(len(solved) / len(task_ids), 4) if task_ids else 0.0,
        "any_repeat_pass_tasks": any_pass,
        "any_repeat_pass_rate": round(len(any_pass) / len(task_ids), 4) if task_ids else 0.0,
        "avg_input_tokens": round(sum(inputs) / len(inputs)) if inputs else None,
        "avg_output_tokens": round(sum(outputs) / len(outputs)) if outputs else None,
        "total_input_tokens": sum(inputs) if inputs else None,
        "total_output_tokens": sum(outputs) if outputs else None,
        "avg_duration_s": round(sum(durations) / len(durations), 1) if durations else None,
    }


def _shared_task_stats(results: dict, arm: str, task_ids: list[str]) -> int:
    solved = 0
    for tid in task_ids:
        rs = [r for r in results["runs"] if r["task_id"] == tid and r["arm"] == arm]
        if rs and all(r["passed"] for r in rs):
            solved += 1
    return solved


def aggregate(results: dict) -> dict[str, Any]:
    arms = list(results.get("arms", {}).keys())
    arm_stats = {a: _arm_stats(results, a) for a in arms}
    task_ids = sorted({r["task_id"] for r in results["runs"]})
    titles = {}
    for r in results["runs"]:
        titles.setdefault(r["task_id"], r.get("title", r["task_id"]))

    per_task: list[dict] = []
    for tid in task_ids:
        row: dict[str, Any] = {"task_id": tid, "title": titles.get(tid, tid), "arms": {}}
        for a in arms:
            rs = [r for r in results["runs"] if r["task_id"] == tid and r["arm"] == a]
            if not rs:
                row["arms"][a] = {"passed": None, "first_failure": None}
                continue
            failing = []
            for r in rs:
                for c in r.get("checks", []):
                    if not c["passed"]:
                        failing.append(f"{c['name']}: {c['message']}")
            row["arms"][a] = {
                "passed": all(r["passed"] for r in rs),
                "first_failure": failing[0] if failing else None,
            }
        per_task.append(row)

    # Skill lift is computed only on tasks that both a skill arm and a plain arm ran.
    lift = None
    lift_basis = None
    skill_arms = [a for a in arms if results["arms"][a].get("skill")]
    plain_arms = [a for a in arms if not results["arms"][a].get("skill")]
    if skill_arms and plain_arms:
        skill_ran = {r["task_id"] for r in results["runs"] if r["arm"] == skill_arms[0]}
        plain_ran = {r["task_id"] for r in results["runs"] if r["arm"] == plain_arms[0]}
        shared = sorted(skill_ran & plain_ran)
        if shared:
            s_solved = _shared_task_stats(results, skill_arms[0], shared)
            p_solved = _shared_task_stats(results, plain_arms[0], shared)
            lift = round((s_solved - p_solved) / len(shared), 4)
            lift_basis = {
                "skillArm": skill_arms[0], "plainArm": plain_arms[0], "tasks": shared,
                "skillSolved": s_solved, "plainSolved": p_solved,
            }
    return {
        "suite": results.get("suite"),
        "runner": results.get("runner"),
        "model": results.get("model"),
        "repeats": results.get("repeats", 1),
        "startedAt": results.get("startedAt"),
        "finishedAt": results.get("finishedAt"),
        "arms": arm_stats,
        "per_task": per_task,
        "skill_lift": lift,
        "lift_basis": lift_basis,
    }


_MARK = {True: "✓", False: "✗", None: "–"}


def render_markdown(results: dict, summary: dict | None = None) -> str:
    s = summary or aggregate(results)
    arms = list(s["arms"].keys())
    lines: list[str] = []
    lines.append(f"# skillbench report — {s['suite']}")
    lines.append("")
    meta = f"runner `{s['runner']}`"
    if s.get("model"):
        meta += f" · model `{s['model']}`"
    meta += f" · repeats {s['repeats']} · {s.get('startedAt', '')} → {s.get('finishedAt', '')}"
    lines.append(meta)
    lines.append("")

    lines.append("| arm | solved | pass@1 | avg input tok | avg output tok | avg duration |")
    lines.append("|---|---|---|---|---|---|")
    for a in arms:
        st = s["arms"][a]
        label = "baseline (no skill)" if not results["arms"][a]["skill"] else "with skill"
        avg_in = st["avg_input_tokens"] if st["avg_input_tokens"] is not None else "-"
        avg_out = st["avg_output_tokens"] if st["avg_output_tokens"] is not None else "-"
        avg_dur = f"{st['avg_duration_s']}s" if st["avg_duration_s"] is not None else "-"
        lines.append(
            f"| {label} | {len(st['solved_tasks'])}/{st['tasks']} ({st['solved_rate']*100:.1f}%) "
            f"| {st['pass_at_1']*100:.1f}% | {avg_in} | {avg_out} | {avg_dur} |"
        )
    lines.append("")
    basis = s.get("lift_basis")
    if s.get("skill_lift") is not None and basis:
        lines.append(
            f"**Skill lift on shared tasks ({', '.join(basis['tasks'])}): "
            f"{s['skill_lift']*100:+.1f} pp "
            f"(baseline {basis['plainSolved']}/{len(basis['tasks'])} → skill {basis['skillSolved']}/{len(basis['tasks'])})**"
        )
        lines.append("")

    cols = " | ".join(arms)
    lines.append(f"| task | {cols} | notes |")
    lines.append("|" + "---|" * (len(arms) + 2))
    for row in s["per_task"]:
        cells = []
        notes = []
        for a in arms:
            cell = row["arms"][a]
            cells.append(_MARK[cell["passed"]])
            if cell["passed"] is None:
                notes.append(f"{a}: not run")
            elif cell["first_failure"]:
                notes.append(f"{a}: {cell['first_failure']}")
        note = notes[0] if notes else ""
        note = note.replace("|", "\\|")[:160]
        lines.append(f"| `{row['task_id']}` {row['title']} | {' | '.join(cells)} | {note} |")
    lines.append("")

    failures = []
    for r in results["runs"]:
        if not r["passed"]:
            failed = [c for c in r.get("checks", []) if not c["passed"]]
            failures.append((r, failed))
    if failures:
        lines.append("## Failures")
        lines.append("")
        for r, failed in failures:
            msgs = "; ".join(f"`{c['name']}` — {c['message']}" for c in failed[:4])
            lines.append(f"- **{r['arm']} / {r['task_id']}** (r{r['repeat']}): {msgs}")
        lines.append("")

    return "\n".join(lines)
