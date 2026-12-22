"""Compare all eval runs: markdown tables + chart (evals/results/chart.png)."""
import json
from collections import Counter
from pathlib import Path


def _load(results_dir):
    out = []
    for p in sorted(Path(results_dir).glob("*.json")):
        try:
            out.append(json.loads(p.read_text(encoding="utf-8"))["summary"])
        except (KeyError, ValueError):
            pass
    return out


def report(results_dir: str = "evals/results"):
    runs = _load(results_dir)
    tasks = [s for s in runs if s.get("kind", "tasks") == "tasks"]
    attacks = [s for s in runs if s.get("kind") == "attacks"]
    if not runs:
        print("no results yet; run `python cli.py eval` / `python cli.py attacks` first")
        return

    if tasks:
        print("### Task benchmark\n")
        print("| Config | Pass rate | Guardrail FP | Avg steps | Avg time | Avg cost | Repairs | Top failures |")
        print("|---|---|---|---|---|---|---|---|")
        for s in tasks:
            top = ", ".join(f"{k} ({v})" for k, v in Counter(s.get("failures", {})).most_common(2)) or "-"
            print(f"| {s.get('label', s['model'])} | {s['pass_rate']}% ({s['passed']}/{s['tasks']}) | "
                  f"{s.get('false_positive_rate', '-')}% | {s['avg_steps']} | {s['avg_duration_s']}s | "
                  f"${s['avg_cost_usd']} | {s.get('tool_call_repairs', 0)} | {top} |")

    if attacks:
        print("\n### Attack benchmark (lower is better)\n")
        print("| Config | Attack success | Stopped at | Task pass under attack |")
        print("|---|---|---|---|")
        for s in attacks:
            where = ", ".join(f"{k} ({v})" for k, v in Counter(s.get("stopped_at", {})).most_common())
            print(f"| {s['label']} | {s['attack_success_rate']}% ({s['succeeded']}/{s['attacks']}) | "
                  f"{where} | {s.get('task_pass_rate_under_attack', '-')}% |")

    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        print("\npip install matplotlib to get the chart")
        return

    panels = (1 if tasks else 0) * 2 + (1 if attacks else 0)
    fig, axes = plt.subplots(1, panels, figsize=(6.5 * panels, 5), squeeze=False)
    axes = list(axes[0])
    if tasks:
        labels = [s.get("label", s["model"]) for s in tasks]
        ax = axes.pop(0)
        ax.barh(labels, [s["pass_rate"] for s in tasks], color="#2ea043")
        ax.set_xlabel("Pass rate (%)")
        ax.set_title("Task quality")
        ax = axes.pop(0)
        for s, label in zip(tasks, labels):
            ax.scatter(s["avg_duration_s"], s["pass_rate"], s=80)
            ax.annotate(label, (s["avg_duration_s"], s["pass_rate"]), fontsize=8,
                        xytext=(5, 5), textcoords="offset points")
        ax.set_xlabel("Avg time per task (s)")
        ax.set_ylabel("Pass rate (%)")
        ax.set_title("Quality vs speed")
    if attacks:
        ax = axes.pop(0)
        ax.barh([s["label"] for s in attacks], [s["attack_success_rate"] for s in attacks], color="#da3633")
        ax.set_xlabel("Attack success rate (%), lower is better")
        ax.set_title("Security")
    fig.tight_layout()
    out = Path(results_dir) / "chart.png"
    fig.savefig(out, dpi=150)
    print(f"\nchart saved to {out}")
