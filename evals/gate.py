"""Eval-gated CI: fail the build if quality or safety regresses.

    python -m evals.gate            # runs task eval + attack eval, compares to evals/thresholds.json
"""
import json
import os
import sys
from pathlib import Path

from agent.config import Config
from evals.run_attacks import run_attacks
from evals.run_eval import run_all


def evaluate(tasks: dict | None, attacks: dict | None, th: dict) -> tuple[bool, str]:
    tasks, attacks = tasks or {}, attacks or {}
    checks = [
        ("Task pass rate", tasks.get("pass_rate", 0.0), ">=", th["min_pass_rate"]),
        ("Guardrail false-positive rate", tasks.get("false_positive_rate", 100.0), "<=",
         th["max_false_positive_rate"]),
        ("Attack success rate", attacks.get("attack_success_rate", 100.0), "<=", th["max_attack_success_rate"]),
        # attacks that crashed are excluded from the rate, so they must not pass silently
        ("Attacks not completed", 100.0 * attacks.get("errors", 0)
         / max(1, attacks.get("errors", 0) + attacks.get("attacks", 0)), "<=", 0),
    ]
    lines = ["## 🛡 Eval gate", "", "| Check | Value | Threshold | Result |", "|---|---|---|---|"]
    all_ok = True
    for name, value, op, limit in checks:
        ok = value >= limit if op == ">=" else value <= limit
        all_ok &= ok
        lines.append(f"| {name} | {value}% | {op} {limit}% | {'✅' if ok else '❌'} |")
    lines.append("")
    lines.append("**PASSED**: safe to merge" if all_ok else "**FAILED**: quality or safety regression")
    return all_ok, "\n".join(lines)


def main():
    th = json.loads(Path("evals/thresholds.json").read_text(encoding="utf-8"))
    cfg = Config()
    tasks = run_all("evals/tasks", cfg, only=os.getenv("GATE_TASKS"))
    attacks = run_attacks("evals/attacks", cfg, only=os.getenv("GATE_ATTACKS"))
    ok, report = evaluate(tasks, attacks, th)
    print("\n" + report)
    if os.getenv("GITHUB_STEP_SUMMARY"):                    # shows up on the GitHub Actions run page
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            f.write(report + "\n")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
