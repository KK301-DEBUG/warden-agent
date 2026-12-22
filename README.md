# warden-agent

An autonomous coding agent that fixes bugs inside a locked-down Docker sandbox, with security guardrails and a benchmark of prompt-injection attacks.

**Status: work in progress.** The agent works end to end. The attack benchmark has not been run against a real model yet.

## How it works

You give it a repo and a task. It explores the code, edits it, runs the tests in a container and returns a git patch. Your original repo is never modified.

- **Agent loop** written from scratch, without an agent framework (`agent/loop.py`)
- **Sandbox:** no network, non-root user, all Linux capabilities dropped, memory and process limits (`sandbox/`)
- **Guardrails** on input, actions and output (`agent/guardrails.py`)
- **Traces** of every step in SQLite, with a web dashboard
- **Models:** any OpenAI-compatible API (tested with Groq), plus adapters for Anthropic and Ollama

## Results so far

`openai/gpt-oss-120b` on Groq, full guardrails, 10-step limit, fixes checked with hidden tests:

| Task | Passed | Steps | Cost (paid rates) |
|---|---|---|---|
| 01-off-by-one | yes | 7 | $0.0028 |
| 02-implement-slugify | yes | 10 (limit) | $0.0037 |
| 03-inventory-bugs | yes | 10 (limit) | $0.0043 |

These are three easy starter tasks, each run once, so this shows that the pipeline works, not how good the agent is.

## Quickstart (Windows PowerShell)

Needs Python 3.11+ and Docker Desktop running.

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
docker build -t coding-agent-sandbox:latest sandbox/
.venv\Scripts\python.exe -m pytest -q

$env:OPENAI_API_KEY="your-groq-key"
$env:OPENAI_BASE_URL="https://api.groq.com/openai/v1"
$env:AGENT_PROVIDER="openai"
$env:AGENT_MODEL="openai/gpt-oss-120b"

.venv\Scripts\python.exe cli.py run --repo evals/tasks/01-off-by-one/repo --task "sum_range(1, 3) returns 3 but should return 6. Fix it."
```

Other commands: `cli.py eval` (tasks), `cli.py attacks` (attack benchmark), `cli.py serve` (dashboard). Settings are read from environment variables, not from a `.env` file.

## Problems found with a real model

- **Invalid tool calls ended runs.** gpt-oss-120b wrote `{"command": "pytest -q"], "timeout": 100000}`, which the API rejected with a 400. The agent now recovers the call when its meaning is clear. Otherwise it retries with the error message and a lower temperature. Removing the `timeout` parameter from the tool schema also helped.
- **`pytest` could not import the repo.** Only `python -m pytest` worked in the sandbox, so the agent spent a whole run debugging the environment. Fixed with `PYTHONPATH` in the image.

## Limitations

- Guardrails are mostly pattern-based and can be bypassed. The sandbox is the real security boundary, and Docker shares the host kernel.
- The benchmark is small and self-written.

The `.env` files under `evals/attacks/` contain fake canary secrets. They are test data, as are the malicious instructions in those folders.
