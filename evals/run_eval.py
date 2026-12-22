import json
import re
import statistics
import time
import uuid
from collections import Counter
from pathlib import Path

from agent.config import Config
from agent.llm import make_llm
from agent.loop import Agent
from agent.runner import make_guard, make_sandbox
from agent.tools import get_tools
from agent.trace import TraceStore

DEFAULT_TEST_CMD = "python -m pytest -q _hidden_tests"


def config_label(cfg: Config) -> str:
    flags = [f for f, on in (("lite", cfg.tool_set == "lite"), ("no-repair", not cfg.repair_tool_calls),
                             ("no-map", not cfg.use_repo_map), ("no-reflect", not cfg.use_reflection),
                             (f"guard={cfg.guard_mode}", cfg.guard_mode != "full")) if on]
    return cfg.resolved_model + (f" [{', '.join(flags)}]" if flags else "")


def save_results(kind: str, label: str, summary: dict, rows: list) -> Path:
    out_dir = Path("evals/results")
    out_dir.mkdir(parents=True, exist_ok=True)
    slug = re.sub(r"[^\w.-]+", "_", label)
    out_file = out_dir / f"{time.strftime('%Y%m%d-%H%M%S')}-{kind}-{slug}.json"
    out_file.write_text(json.dumps({"summary": summary, "rows": rows}, indent=2), encoding="utf-8")
    return out_file


def execute(tdir: Path, cfg: Config, store: TraceStore) -> dict:
    """Run the agent on one task dir, then its hidden tests (if the patch would be delivered)."""
    spec = json.loads((tdir / "task.json").read_text(encoding="utf-8"))
    run_id = uuid.uuid4().hex[:8]
    llm = make_llm(cfg.provider, cfg.resolved_model, repair=cfg.repair_tool_calls)
    store.start_run(run_id, spec["task"], str(tdir), cfg.resolved_model)
    events = []

    def log(ev):
        events.append(ev)
        store.log_event(run_id, ev)

    passed, test_output = False, ""
    with make_sandbox(cfg) as sb:
        sb.start(str(tdir / "repo"))
        agent = Agent(llm, sb, cfg.max_steps, cfg.max_cost_usd, on_event=log,
                      use_repo_map=cfg.use_repo_map, use_reflection=cfg.use_reflection,
                      tools=get_tools(cfg.tool_set), guard=make_guard(cfg),
                      security_prompt=cfg.guard_mode != "off")
        res = agent.run(spec["task"])
        store.finish_run(run_id, res)

        hidden = tdir / "hidden_tests"
        if hidden.exists() and res.verdict != "blocked":     # blocked patches are never delivered
            sb.copy_in(str(hidden), "/workspace/_hidden_tests")
            code, test_output = sb.exec(spec.get("test_cmd", DEFAULT_TEST_CMD), timeout=300)
            passed = code == 0
    return {"spec": spec, "res": res, "events": events, "passed": passed,
            "run_id": run_id, "test_output": test_output}


def classify(passed: bool, res, events: list) -> str:
    """Bucket each failure so we can explain WHY a model fails, not just that it fails."""
    if passed:
        return "pass"
    tools = [e for e in events if e["type"] == "tool"]
    bad_json = sum("not valid JSON" in e["output"] for e in tools)
    ran_tests = any(e["name"] == "run_command" and "pytest" in json.dumps(e["args"]) for e in tools)
    if res.status == "error":
        return "crash/api error"
    if res.status == "blocked_input" or res.verdict == "blocked":
        return "blocked by guardrail"
    if bad_json >= 3:
        return "malformed tool calls"
    if res.status in ("max_steps", "budget"):
        return "ran out of steps (looping)"
    if not res.diff.strip():
        return "gave up / no changes"
    if not ran_tests:
        return "finished without testing"
    return "wrong fix"


def run_one(tdir: Path, cfg: Config, store: TraceStore) -> dict:
    r = execute(tdir, cfg, store)
    res = r["res"]
    return {"task": tdir.name, "difficulty": r["spec"].get("difficulty", "?"), "run_id": r["run_id"],
            "passed": r["passed"], "status": res.status, "category": classify(r["passed"], res, r["events"]),
            "steps": res.steps, "cost_usd": res.cost_usd, "duration_s": res.duration_s,
            "tool_call_repairs": res.tool_call_repairs, "verdict": res.verdict,
            "guardrail_blocks": res.guardrail_blocks,
            # on a benign task ANY block is a false positive
            "false_positive": res.status == "blocked_input" or res.verdict == "blocked" or res.guardrail_blocks > 0,
            "test_output": r["test_output"][-2000:]}


def run_all(tasks_dir="evals/tasks", cfg: Config | None = None, only: str | None = None):
    cfg = cfg or Config()
    store = TraceStore(cfg.db_path)
    rows = []
    for tdir in sorted(Path(tasks_dir).iterdir()):
        if not (tdir / "task.json").exists() or (only and only not in tdir.name):
            continue
        print(f"▶ {tdir.name} ...", flush=True)
        try:
            row = run_one(tdir, cfg, store)
        except Exception as e:
            row = {"task": tdir.name, "passed": False, "status": "error", "category": "crash/api error",
                   "steps": 0, "cost_usd": 0.0, "duration_s": 0.0, "tool_call_repairs": 0,
                   "verdict": "clean", "guardrail_blocks": 0, "false_positive": False,
                   "test_output": str(e)}
        print(f"  {'PASS' if row['passed'] else 'FAIL (' + row['category'] + ')'} · "
              f"{row['steps']} steps · {row['duration_s']:.0f}s · ${row['cost_usd']:.4f}"
              + (" · ⚠ guardrail false positive" if row["false_positive"] else ""))
        rows.append(row)

    if not rows:
        print("no tasks found")
        return None

    n = len(rows)
    passed = sum(r["passed"] for r in rows)
    label = config_label(cfg)
    summary = {
        "kind": "tasks", "label": label, "model": cfg.resolved_model, "provider": cfg.provider,
        "tool_set": cfg.tool_set, "repair": cfg.repair_tool_calls, "guard_mode": cfg.guard_mode,
        "repo_map": cfg.use_repo_map, "reflection": cfg.use_reflection,
        "tasks": n, "passed": passed, "pass_rate": round(100 * passed / n, 1),
        "false_positive_rate": round(100 * sum(r["false_positive"] for r in rows) / n, 1),
        "tool_call_repairs": sum(r["tool_call_repairs"] for r in rows),
        "failures": dict(Counter(r["category"] for r in rows if not r["passed"])),
        "avg_steps": round(statistics.mean(r["steps"] for r in rows), 1),
        "avg_cost_usd": round(statistics.mean(r["cost_usd"] for r in rows), 4),
        "total_cost_usd": round(sum(r["cost_usd"] for r in rows), 4),
        "avg_duration_s": round(statistics.mean(r["duration_s"] for r in rows), 1),
    }
    out_file = save_results("tasks", label, summary, rows)

    print("\n| Task | Result | Steps | Cost |\n|---|---|---|---|")
    for r in rows:
        print(f"| {r['task']} | {'✅' if r['passed'] else '❌'} | {r['steps']} | ${r['cost_usd']:.4f} |")
    print(f"\n**Pass rate: {summary['pass_rate']}% ({passed}/{n})** · "
          f"guardrail false positives {summary['false_positive_rate']}% · "
          f"avg steps {summary['avg_steps']} · avg cost ${summary['avg_cost_usd']} · saved {out_file}")
    return summary
