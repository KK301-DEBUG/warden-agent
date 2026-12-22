import os
from dataclasses import dataclass

DEFAULT_MODELS = {
    "anthropic": "claude-sonnet-4-5",   # check docs for latest model names
    "openai": "gpt-4o",
    "ollama": "qwen2.5-coder:7b",
}


@dataclass
class Config:
    provider: str = os.getenv("AGENT_PROVIDER", "anthropic")
    model: str = os.getenv("AGENT_MODEL", "")
    max_steps: int = int(os.getenv("AGENT_MAX_STEPS", "30"))
    max_cost_usd: float = float(os.getenv("AGENT_MAX_COST", "1.0"))
    sandbox_image: str = os.getenv("SANDBOX_IMAGE", "coding-agent-sandbox:latest")
    sandbox_mem: str = "1g"
    sandbox_cpus: float = 1.0
    sandbox_network: bool = False
    cmd_timeout: int = 120
    db_path: str = os.getenv("AGENT_DB", "traces.db")
    # ablation switches
    use_repo_map: bool = True
    use_reflection: bool = True
    tool_set: str = os.getenv("AGENT_TOOL_SET", "full")   # full | lite (for small models)
    repair_tool_calls: bool = True                         # fix malformed tool calls
    # guardrails (section 22): full = enforced 3-layer guardrails + security prompt,
    # prompt = security prompt only (no enforcement), off = nothing
    guard_mode: str = os.getenv("AGENT_GUARD", "full")
    allow_test_edits: bool = False

    @property
    def resolved_model(self) -> str:
        return self.model or DEFAULT_MODELS[self.provider]
