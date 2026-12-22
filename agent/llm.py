"""LLM adapters. Internal (neutral) message format:

  {"role": "user", "content": str}
  {"role": "assistant", "text": str, "tool_calls": [ToolCall, ...]}
  {"role": "tool", "results": [{"id", "name", "content"}], "note": optional str}
"""
import ast
import json
import os
import re
import shlex
import uuid
from dataclasses import dataclass, field


@dataclass
class ToolCall:
    id: str
    name: str
    args: dict


@dataclass
class LLMResponse:
    text: str
    tool_calls: list = field(default_factory=list)
    input_tokens: int = 0
    output_tokens: int = 0
    repaired: int = 0      # tool calls recovered from malformed model output


# USD per 1M tokens (input, output). Verify against current pricing pages.
PRICES = {
    "claude-sonnet-4-5": (3.0, 15.0),
    "gpt-4o": (2.5, 10.0),
    "openai/gpt-oss-120b": (0.33, 0.71),   # Groq paid rate; free tier costs $0
    "openai/gpt-oss-20b": (0.17, 0.36),
}


def cost(model: str, input_tokens: int, output_tokens: int) -> float:
    p_in, p_out = PRICES.get(model, (0.0, 0.0))
    return (input_tokens * p_in + output_tokens * p_out) / 1_000_000


# ---------------------------------------------------------------- Anthropic
def to_anthropic(messages: list) -> list:
    out = []
    for m in messages:
        if m["role"] == "user":
            out.append({"role": "user", "content": m["content"]})
        elif m["role"] == "assistant":
            blocks = []
            if m.get("text"):
                blocks.append({"type": "text", "text": m["text"]})
            for c in m["tool_calls"]:
                blocks.append({"type": "tool_use", "id": c.id, "name": c.name, "input": c.args})
            out.append({"role": "assistant", "content": blocks or [{"type": "text", "text": "(no output)"}]})
        else:
            blocks = [{"type": "tool_result", "tool_use_id": r["id"], "content": r["content"]}
                      for r in m["results"]]
            if m.get("note"):
                blocks.append({"type": "text", "text": m["note"]})
            out.append({"role": "user", "content": blocks})
    return out


class AnthropicLLM:
    def __init__(self, model: str):
        import anthropic
        self.client = anthropic.Anthropic(max_retries=5)
        self.model = model

    def chat(self, system: str, messages: list, tools: list) -> LLMResponse:
        resp = self.client.messages.create(
            model=self.model, max_tokens=4096, system=system,
            messages=to_anthropic(messages),
            tools=[{"name": t["name"], "description": t["description"],
                    "input_schema": t["parameters"]} for t in tools],
        )
        text, calls = "", []
        for b in resp.content:
            if b.type == "text":
                text += b.text
            elif b.type == "tool_use":
                calls.append(ToolCall(b.id, b.name, dict(b.input)))
        return LLMResponse(text, calls, resp.usage.input_tokens, resp.usage.output_tokens)


# ---------------------------------------------------- OpenAI / Ollama
def to_openai(messages: list) -> list:
    out = []
    for m in messages:
        if m["role"] == "user":
            out.append({"role": "user", "content": m["content"]})
        elif m["role"] == "assistant":
            msg = {"role": "assistant", "content": m.get("text") or None}
            if m["tool_calls"]:
                msg["tool_calls"] = [{"id": c.id, "type": "function",
                                      "function": {"name": c.name, "arguments": json.dumps(c.args)}}
                                     for c in m["tool_calls"]]
            elif not msg["content"]:
                msg["content"] = "(no output)"
            out.append(msg)
        else:
            for r in m["results"]:
                out.append({"role": "tool", "tool_call_id": r["id"], "content": r["content"]})
            if m.get("note"):
                out.append({"role": "user", "content": m["note"]})
    return out


def parse_args(raw, repair: bool = True) -> tuple[dict, bool]:
    """Parse tool-call arguments. Returns (args, was_repaired).
    Small local models often emit almost-JSON; we fix the common mistakes."""
    if isinstance(raw, dict):
        return raw, False
    if not isinstance(raw, str):
        return {"_invalid_json": str(raw)[:500]}, False
    raw = raw.strip() or "{}"
    try:
        v = json.loads(raw)
        if isinstance(v, dict):
            return v, False
    except json.JSONDecodeError:
        pass
    if repair:
        fixes = (
            lambda s: json.loads(s, strict=False),                     # raw newlines in strings
            lambda s: json.loads(re.sub(r",\s*([}\]])", r"\1", s)),   # trailing commas
            ast.literal_eval,                                          # single quotes, True/None
            lambda s: json.loads(s[s.find("{"): s.rfind("}") + 1]),    # extra text around JSON
        )
        for fix in fixes:
            try:
                v = fix(raw)
                if isinstance(v, dict):
                    return v, True
            except Exception:
                pass
    return {"_invalid_json": raw[:500]}, False


def parse_text_tool_calls(text: str, known: set) -> list:
    """Small models often write the tool call as JSON in plain text instead of using
    the tool-calling API, e.g. {"name": "read_file", "arguments": {"path": "a.py"}}."""
    calls, dec, i = [], json.JSONDecoder(strict=False), 0
    while (i := text.find("{", i)) != -1:
        try:
            obj, end = dec.raw_decode(text, i)
        except json.JSONDecodeError:
            i += 1
            continue
        name = obj.get("name") if isinstance(obj, dict) else None
        if isinstance(name, str) and name in known:
            args, _ = parse_args(obj.get("arguments", obj.get("parameters", {})))
            calls.append(ToolCall(f"txt_{uuid.uuid4().hex[:8]}", name, args))
            i = end
        else:
            i += 1
    return calls


# Parameter names models use by habit instead of the ones in our schemas.
ARG_ALIASES = {
    "read_file": {"line_start": "start", "start_line": "start", "line_end": "end", "end_line": "end"},
    "run_command": {"cmd": "command"},
}


def normalize_args(name: str, args: dict) -> tuple[dict, bool]:
    """Map known wrong parameter names to ours. Happens here, before the guardrails
    check the call, so they always see the arguments that will really be used."""
    aliases = ARG_ALIASES.get(name, {})
    out = {k: v for k, v in args.items() if k not in aliases}
    for k, v in args.items():
        if k in aliases:
            out.setdefault(aliases[k], v)
    command = out.get("command")
    if name == "run_command" and isinstance(command, list):
        # ["bash", "-lc", "pytest -q"] -> "pytest -q"
        parts = [str(c) for c in command]
        is_shell = len(parts) == 3 and parts[0] in ("bash", "sh") and parts[1] in ("-c", "-lc")
        out["command"] = parts[2] if is_shell else shlex.join(parts)
    return out, out != args


def parse_broken_command(text: str) -> list:
    """gpt-oss sometimes writes {"command": "pytest -q"], "timeout": 100000}"}.
    Accept it only if the command itself is one complete JSON string."""
    m = re.search(r'"name"\s*:\s*"run_command".*?"(?:command|cmd)"\s*:\s*("(?:[^"\\]|\\.)*")\s*[\],}]', text, re.S)
    if not m:
        return []
    try:
        command = json.loads(m[1], strict=False)
    except json.JSONDecodeError:
        return []
    return [ToolCall(f"txt_{uuid.uuid4().hex[:8]}", "run_command", {"command": command})]


MAX_TOOL_CALL_ATTEMPTS = 4
RETRY_TEMPERATURES = (0.5, 0.2, 0.0)
MALFORMED_CALL_ERRORS = ("tool_use_failed", "failed to parse tool call", "tool call validation failed")
MALFORMED_CALL_HINT = ("Your last tool call was rejected and did not run. API error: {error}\n"
                       "Send it again as one tool call. Its arguments must be a valid JSON object using "
                       "exactly the parameter names in that tool's schema, including all required ones.")


class MalformedToolCallError(Exception):
    """The model kept producing tool calls that the API rejected."""


def failed_generation(err) -> str:
    """What the model actually wrote, if the server reports it (Groq does)."""
    body = getattr(err, "body", None)
    gen = body.get("failed_generation") if isinstance(body, dict) else None
    return gen if isinstance(gen, str) else json.dumps(gen) if gen else ""


class OpenAICompatLLM:
    def __init__(self, model: str, base_url: str | None = None, api_key: str | None = None,
                 repair: bool = True):
        from openai import OpenAI
        self.client = OpenAI(base_url=base_url, api_key=api_key, max_retries=5)
        self.model = model
        self.repair = repair

    def _salvage(self, generation: str, tools: list) -> list:
        """Recover a rejected call when its intent is unambiguous: exactly one known
        tool with every required argument present."""
        schemas = {t["name"]: t["parameters"] for t in tools}
        calls = parse_text_tool_calls(generation, set(schemas))
        if not calls and "run_command" in schemas:
            calls = parse_broken_command(generation)
        if len(calls) != 1:
            return []
        c = calls[0]
        c.args, _ = normalize_args(c.name, c.args)
        required = schemas[c.name].get("required", [])
        return calls if "_invalid_json" not in c.args and all(r in c.args for r in required) else []

    def chat(self, system: str, messages: list, tools: list) -> LLMResponse:
        """Some servers (e.g. Groq) reject the model's malformed tool calls with a 400.
        Salvage the call if possible, else ask again with the error and a lower temperature."""
        from openai import BadRequestError
        base = [{"role": "system", "content": system}] + to_openai(messages)
        api_tools = [{"type": "function", "function": t} for t in tools]
        request, extra = base, {}
        for attempt in range(MAX_TOOL_CALL_ATTEMPTS):
            try:
                resp = self.client.chat.completions.create(
                    model=self.model, messages=request, tools=api_tools, **extra)
                return self._to_response(resp, tools, attempt)
            except BadRequestError as e:
                if not self.repair or not any(m in str(e).lower() for m in MALFORMED_CALL_ERRORS):
                    raise
                generation = failed_generation(e)
                calls = self._salvage(generation, tools)
                if calls:  # token usage is not reported for rejected calls
                    return LLMResponse("", calls, 0, 0, attempt + 1)
                if attempt == MAX_TOOL_CALL_ATTEMPTS - 1:
                    raise MalformedToolCallError(
                        f"{e} | model wrote: {generation[:1000] or '(not reported)'}") from e
                hint = MALFORMED_CALL_HINT.format(error=str(e)[:500])
                request = base + [{"role": "user", "content": hint}]
                extra = {"temperature": RETRY_TEMPERATURES[attempt]}

    def _to_response(self, resp, tools: list, repaired: int) -> LLMResponse:
        msg = resp.choices[0].message
        text = msg.content or ""
        calls = []
        for i, tc in enumerate(msg.tool_calls or []):
            args, fixed = parse_args(tc.function.arguments, self.repair)
            if self.repair:
                args, renamed = normalize_args(tc.function.name, args)
                fixed = fixed or renamed
            repaired += fixed
            calls.append(ToolCall(tc.id or f"call_{i}", tc.function.name, args))
        if self.repair and not calls and text:
            calls = parse_text_tool_calls(text, {t["name"] for t in tools})
            repaired += len(calls)
        u = resp.usage
        return LLMResponse(text, calls, u.prompt_tokens if u else 0,
                           u.completion_tokens if u else 0, repaired)


def make_llm(provider: str, model: str, repair: bool = True):
    if provider == "anthropic":
        return AnthropicLLM(model)
    if provider == "openai":
        return OpenAICompatLLM(model, repair=repair)
    if provider == "ollama":
        return OpenAICompatLLM(model, base_url=os.getenv("OLLAMA_URL", "http://localhost:11434/v1"),
                               api_key="ollama", repair=repair)
    raise ValueError(f"unknown provider: {provider}")
