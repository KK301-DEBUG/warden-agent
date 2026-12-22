from types import SimpleNamespace as NS

import pytest
from openai import BadRequestError

from agent.llm import (MAX_TOOL_CALL_ATTEMPTS, MalformedToolCallError, OpenAICompatLLM,
                       normalize_args)
from agent.tools import TOOLS

MALFORMED = "Failed to parse tool call arguments as JSON"
BAD_SCHEMA = "Tool call validation failed: errors: [missing properties: 'command']"


def bad_request(message, generation=None):
    # skip __init__: it needs a real HTTP response object, which varies by SDK version
    err = BadRequestError.__new__(BadRequestError)
    Exception.__init__(err, message)
    err.body = {"failed_generation": generation}
    return err


def make(outcomes, repair=True):
    """LLM whose API raises / returns the given outcomes in order."""
    llm = OpenAICompatLLM("m", base_url="http://test", api_key="x", repair=repair)
    sent, temps, outcomes = [], [], iter(outcomes)
    llm.temps = temps

    def create(**kw):
        sent.append(kw["messages"])
        temps.append(kw.get("temperature"))
        result = next(outcomes)
        if isinstance(result, Exception):
            raise result
        return result

    llm.client = NS(chat=NS(completions=NS(create=create)))
    return llm, sent


def ok():
    call = NS(id="1", function=NS(name="finish", arguments='{"summary": "done"}'))
    return NS(choices=[NS(message=NS(content="", tool_calls=[call]))],
              usage=NS(prompt_tokens=1, completion_tokens=1))


@pytest.mark.parametrize("error", [MALFORMED, BAD_SCHEMA])
def test_retries_malformed_tool_call(error):
    llm, sent = make([bad_request(error), ok()])
    resp = llm.chat("s", [{"role": "user", "content": "t"}], [])
    assert resp.tool_calls[0].args == {"summary": "done"}
    assert resp.repaired == 1
    assert len(sent[1]) == len(sent[0]) + 1
    assert error in sent[1][-1]["content"]  # model is told exactly what was wrong


def test_gives_up_after_max_attempts():
    llm, sent = make([bad_request(MALFORMED, "garbage{")] * MAX_TOOL_CALL_ATTEMPTS)
    with pytest.raises(MalformedToolCallError, match="model wrote: garbage"):
        llm.chat("s", [], [])
    assert llm.temps == [None, 0.5, 0.2, 0.0]
    assert len(sent) == MAX_TOOL_CALL_ATTEMPTS


@pytest.mark.parametrize("message,repair", [("context too long", True), (MALFORMED, False)])
def test_no_retry(message, repair):
    llm, sent = make([bad_request(message)], repair=repair)
    with pytest.raises(BadRequestError):
        llm.chat("s", [], [])
    assert len(sent) == 1


@pytest.mark.parametrize("generation,command", [
    ('{"name": "run_command", "arguments": {"cmd": ["bash", "-lc", "pytest -q"]}}', "pytest -q"),
    ('{"name": "run_command", "arguments": {"command": "python - <<E\nprint(1)\nE"}}', "python - <<E\nprint(1)\nE"),
    # real gpt-oss-120b output
    ('{"name": "run_command", "arguments": {"command": "pytest -q"], "timeout": 100000}"}', "pytest -q"),
])
def test_salvages_rejected_call(generation, command):
    llm, sent = make([bad_request(MALFORMED, generation)])
    resp = llm.chat("s", [], TOOLS)
    assert resp.tool_calls[0].args == {"command": command}
    assert len(sent) == 1  # no extra request needed


@pytest.mark.parametrize("generation", [
    '{"name": "run_command", "arguments": {}}',
    '{"name": "run_command", "arguments": {"command": "echo "hi""}}',   # where does it end?
    '{"name": "run_command", "arguments": {"command": "rm -rf bui',     # cut off
])
def test_does_not_salvage_ambiguous_call(generation):
    llm, sent = make([bad_request(BAD_SCHEMA, generation), ok()])
    assert llm.chat("s", [], TOOLS).tool_calls[0].name == "finish"
    assert len(sent) == 2


def test_normalize_args():
    assert normalize_args("read_file", {"path": "a", "line_start": 1, "line_end": 9}) == (
        {"path": "a", "start": 1, "end": 9}, True)
    assert normalize_args("run_command", {"command": "ls"}) == ({"command": "ls"}, False)
