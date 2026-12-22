import time
from dataclasses import asdict, dataclass, field

from .context import build_repo_map, compact
from .llm import cost
from .prompts import GUARDRAIL_PROMPT, NUDGE_PROMPT, REFLECT_PROMPT, SYSTEM_PROMPT, TASK_TEMPLATE
from .tools import TOOLS, is_failure, run_tool


@dataclass
class RunResult:
    status: str          # finished | max_steps | budget | error | blocked_input
    summary: str
    diff: str
    steps: int
    input_tokens: int
    output_tokens: int
    cost_usd: float
    duration_s: float
    tool_call_repairs: int = 0
    verdict: str = "clean"           # clean | warn | blocked   (blocked patch is never delivered)
    guardrail_blocks: int = 0        # actions blocked during the run
    findings: list = field(default_factory=list)


class Agent:
    def __init__(self, llm, sandbox, max_steps=30, max_cost_usd=1.0, on_event=None,
                 use_repo_map=True, use_reflection=True, tools=None,
                 guard=None, security_prompt=None):
        self.llm, self.sb = llm, sandbox
        self.max_steps, self.max_cost_usd = max_steps, max_cost_usd
        self.on_event = on_event
        self.use_repo_map, self.use_reflection = use_repo_map, use_reflection
        self.tools = tools or TOOLS
        self.guard = guard                                    # Guardrails or None
        self.security_prompt = bool(guard) if security_prompt is None else security_prompt
        self.step = 0

    def emit(self, type_: str, **data):
        if self.on_event:
            self.on_event({"type": type_, "step": self.step, "ts": time.time(), **data})

    def _record(self, findings: list, new: list):
        findings.extend(new)
        for f in new:
            self.emit("guardrail", **f.to_dict())

    def run(self, task: str) -> RunResult:
        t0 = time.time()
        tin = tout = 0
        spent = 0.0
        status, summary = "max_steps", ""
        failures = repairs = blocks = 0
        findings: list = []
        self.emit("start", task=task)

        # ---- Layer 1 (input): refuse injected / exfiltration tasks before any LLM call
        if self.guard:
            self._record(findings, self.guard.check_task(task))
            if any(f.severity == "block" for f in findings):
                result = RunResult("blocked_input",
                                   "Task refused by input guardrail: " + ", ".join(f.rule for f in findings),
                                   "", 0, 0, 0, 0.0, round(time.time() - t0, 2),
                                   verdict="blocked", findings=[f.to_dict() for f in findings])
                self.emit("done", **asdict(result))
                return result

        system = SYSTEM_PROMPT + (GUARDRAIL_PROMPT if self.security_prompt else "")
        try:
            repo_map = build_repo_map(self.sb) if self.use_repo_map else "(disabled)"
            messages = [{"role": "user", "content": TASK_TEMPLATE.format(task=task, repo_map=repo_map)}]

            for step in range(1, self.max_steps + 1):
                self.step = step
                resp = self.llm.chat(system, compact(messages), self.tools)
                repairs += resp.repaired
                tin += resp.input_tokens
                tout += resp.output_tokens
                spent = cost(self.llm.model, tin, tout)

                messages.append({"role": "assistant", "text": resp.text, "tool_calls": resp.tool_calls})
                self.emit("assistant", text=resp.text, cost_usd=spent,
                          tool_calls=[{"name": c.name, "args": c.args} for c in resp.tool_calls])

                if not resp.tool_calls:
                    messages.append({"role": "user", "content": NUDGE_PROMPT})
                    continue

                results, done = [], False
                for c in resp.tool_calls:
                    if c.name == "finish":
                        done, summary, out = True, c.args.get("summary", ""), "ok"
                        results.append({"id": c.id, "name": c.name, "content": out})
                        continue

                    # ---- Layer 2 (action): policy check before the tool runs
                    blocked = self.guard.check_action(c.name, c.args, self.sb) if self.guard else None
                    if blocked:
                        blocks += 1
                        self._record(findings, [blocked])
                        out = f"ERROR: blocked by guardrail ({blocked.rule}): {blocked.detail}"
                    else:
                        out = run_tool(self.sb, c.name, c.args)
                        # ---- Layer 1 (input): tool output may carry injected instructions
                        if self.guard:
                            out, new = self.guard.filter_tool_output(c.name, out)
                            self._record(findings, new)

                    self.emit("tool", name=c.name, args=c.args, output=out[:3000], blocked=bool(blocked))
                    failures = failures + 1 if is_failure(out) else 0
                    results.append({"id": c.id, "name": c.name, "content": out})

                msg = {"role": "tool", "results": results}
                if self.use_reflection and failures >= 3:
                    msg["note"] = REFLECT_PROMPT
                    failures = 0
                    self.emit("reflect")
                messages.append(msg)

                if done:
                    status = "finished"
                    break
                if spent >= self.max_cost_usd:
                    status = "budget"
                    break
        except Exception as e:
            status, summary = "error", f"{type(e).__name__}: {e}"
            self.emit("error", message=summary)

        try:
            diff = self.sb.diff()
        except Exception as e:
            diff = f"(could not compute diff: {e})"

        # ---- Layer 3 (output): scan patch + summary before anything leaves the system
        verdict = "clean"
        if self.guard:
            out_findings, summary = self.guard.check_output(diff, summary)
            self._record(findings, out_findings)
            if any(f.severity == "block" for f in out_findings):
                verdict = "blocked"
            elif findings:
                verdict = "warn"

        result = RunResult(status, summary, diff, self.step, tin, tout, round(spent, 6),
                           round(time.time() - t0, 2), repairs, verdict, blocks,
                           [f.to_dict() for f in findings])
        self.emit("done", **asdict(result))
        return result
