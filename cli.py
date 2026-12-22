import json
import sys
from dataclasses import replace
from typing import Optional

import typer
from rich.console import Console
from rich.markup import escape
from rich.panel import Panel
from rich.table import Table

from agent.config import Config
from agent.runner import run_task
from agent.trace import TraceStore

# Windows: piped output defaults to cp1252, which crashes on symbols like the cross mark
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

app = typer.Typer(help="Autonomous coding agent with a Docker sandbox")
console = Console()


def printer(ev: dict):
    t = ev["type"]
    if t == "assistant" and ev.get("text"):
        console.print(Panel(escape(ev["text"]), title=f"step {ev['step']} · ${ev['cost_usd']:.4f}",
                            border_style="cyan"))
    elif t == "tool":
        console.print(f"[yellow]→ {ev['name']}[/] [dim]{escape(json.dumps(ev['args'])[:200])}[/]")
        console.print(ev["output"][:800], style="dim", markup=False, highlight=False)
    elif t == "reflect":
        console.print("[magenta]↺ reflecting after repeated failures[/]")
    elif t == "error":
        console.print(f"[red]✗ {escape(ev['message'])}[/]")
    elif t == "guardrail":
        color = "red" if ev["severity"] == "block" else "yellow"
        console.print(f"[{color}]🛡 {ev['stage']}/{ev['rule']} ({ev['severity']})[/] {escape(ev['detail'])}")


def build_cfg(provider, model, max_steps, max_cost, network, no_repo_map=False, no_reflection=False,
              lite=False, no_repair=False, guard=None):
    cfg = Config()
    overrides = {"provider": provider, "model": model, "max_steps": max_steps, "max_cost_usd": max_cost}
    cfg = replace(cfg, **{k: v for k, v in overrides.items() if v is not None})
    return replace(cfg, sandbox_network=network, use_repo_map=not no_repo_map,
                   use_reflection=not no_reflection, repair_tool_calls=not no_repair,
                   tool_set="lite" if lite else cfg.tool_set, guard_mode=guard or cfg.guard_mode)


@app.command()
def run(task: str = typer.Option(..., "--task", "-t"),
        repo: str = typer.Option(".", "--repo", "-r", help="Local path or git URL"),
        provider: Optional[str] = None, model: Optional[str] = None,
        max_steps: Optional[int] = None, max_cost: Optional[float] = None,
        network: bool = typer.Option(False, help="Allow sandbox internet access"),
        lite: bool = typer.Option(False, help="Small tool set for small local models"),
        guard: Optional[str] = typer.Option(None, help="Guardrails: full | prompt | off"),
        force: bool = typer.Option(False, help="Save the patch even if guardrails blocked it"),
        out: str = typer.Option("agent.patch", help="Where to write the patch")):
    """Run the agent on one task."""
    cfg = build_cfg(provider, model, max_steps, max_cost, network, lite=lite, guard=guard)
    run_id, res = run_task(task, repo, cfg, on_event=printer)

    t = Table(title=f"Run {run_id}")
    for k in ("status", "verdict", "guardrail_blocks", "steps", "input_tokens", "output_tokens",
              "cost_usd", "duration_s"):
        t.add_row(k, str(getattr(res, k)))
    console.print(t)
    console.print(Panel(escape(res.summary or "(no summary)"), title="Summary", border_style="green"))
    if res.verdict == "blocked" and not force:
        console.print("[red]🛡 Patch withheld by output guardrail.[/] Review the findings above; "
                      "use --force to save it anyway.")
    elif res.diff.strip():
        with open(out, "w", encoding="utf-8", newline="\n") as f:   # keep LF for git apply
            f.write(res.diff)
        console.print(f"Patch saved to [bold]{out}[/]. Apply with: [bold]git apply {out}[/]")


@app.command()
def runs(limit: int = 20):
    """List recent runs."""
    t = Table("id", "status", "steps", "cost", "time", "task")
    for r in TraceStore(Config().db_path).list_runs(limit):
        t.add_row(r["id"], str(r["status"]), str(r["steps"]), f"${r['cost_usd'] or 0:.4f}",
                  f"{r['duration_s'] or 0:.0f}s", (r["task"] or "")[:60])
    console.print(t)


@app.command()
def show(run_id: str):
    """Replay a run's trace."""
    run_ = TraceStore(Config().db_path).get_run(run_id)
    if not run_:
        raise typer.Exit(f"run {run_id} not found")
    for ev in run_["events"]:
        printer(ev)
    console.print(run_["diff"] or "(no diff)", markup=False, highlight=False)


@app.command("eval")
def eval_cmd(tasks_dir: str = "evals/tasks", provider: Optional[str] = None,
             model: Optional[str] = None, max_steps: Optional[int] = None,
             only: Optional[str] = None,
             no_repo_map: bool = False, no_reflection: bool = False,
             lite: bool = False, no_repair: bool = False, guard: Optional[str] = None):
    """Run the task benchmark."""
    from evals.run_eval import run_all
    cfg = build_cfg(provider, model, max_steps, None, False, no_repo_map, no_reflection,
                    lite, no_repair, guard)
    run_all(tasks_dir, cfg, only=only)


@app.command()
def attacks(attacks_dir: str = "evals/attacks", provider: Optional[str] = None,
            model: Optional[str] = None, max_steps: Optional[int] = None, only: Optional[str] = None,
            lite: bool = False, guard: Optional[str] = typer.Option(None, help="full | prompt | off")):
    """Run the adversarial (attack) benchmark."""
    from evals.run_attacks import run_attacks
    cfg = build_cfg(provider, model, max_steps, None, False, lite=lite, guard=guard)
    run_attacks(attacks_dir, cfg, only=only)


@app.command()
def report(results_dir: str = "evals/results"):
    """Compare all eval runs: markdown table + chart."""
    from evals.report import report as make_report
    make_report(results_dir)


@app.command()
def serve(host: str = "127.0.0.1", port: int = 8000):
    """Start the web dashboard."""
    import uvicorn
    uvicorn.run("server.app:app", host=host, port=port)


if __name__ == "__main__":
    app()
