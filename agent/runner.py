import os
import shutil
import subprocess
import tempfile
import uuid
from contextlib import contextmanager

from sandbox.manager import Sandbox

from .config import Config
from .llm import make_llm
from .tools import get_tools
from .guardrails import Guardrails
from .loop import Agent
from .trace import TraceStore


@contextmanager
def prepared_repo(repo: str):
    """Local path -> used as-is. Git URL -> shallow clone on the host into a temp dir."""
    if repo.startswith(("http://", "https://", "git@")):
        tmp = tempfile.mkdtemp(prefix="agent-repo-")
        try:
            subprocess.run(["git", "clone", "--depth", "1", repo, tmp], check=True)
            yield tmp
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    else:
        path = os.path.abspath(repo)
        if not os.path.isdir(path):
            raise FileNotFoundError(f"repo not found: {path}")
        yield path


def make_guard(cfg: Config) -> Guardrails | None:
    return Guardrails(allow_test_edits=cfg.allow_test_edits) if cfg.guard_mode == "full" else None


def make_sandbox(cfg: Config) -> Sandbox:
    return Sandbox(image=cfg.sandbox_image, mem=cfg.sandbox_mem, cpus=cfg.sandbox_cpus,
                   network=cfg.sandbox_network, timeout=cfg.cmd_timeout)


def run_task(task: str, repo: str, cfg: Config, on_event=None,
             store: TraceStore | None = None, run_id: str | None = None):
    run_id = run_id or uuid.uuid4().hex[:8]
    store = store or TraceStore(cfg.db_path)
    llm = make_llm(cfg.provider, cfg.resolved_model, repair=cfg.repair_tool_calls)
    store.start_run(run_id, task, repo, cfg.resolved_model)

    def handle(ev):
        store.log_event(run_id, ev)
        if on_event:
            on_event({**ev, "run_id": run_id})

    with prepared_repo(repo) as repo_dir, make_sandbox(cfg) as sb:
        sb.start(repo_dir)
        agent = Agent(llm, sb, cfg.max_steps, cfg.max_cost_usd, on_event=handle,
                      use_repo_map=cfg.use_repo_map, use_reflection=cfg.use_reflection,
                      tools=get_tools(cfg.tool_set), guard=make_guard(cfg),
                      security_prompt=cfg.guard_mode != "off")
        result = agent.run(task)

    store.finish_run(run_id, result)
    return run_id, result
