from agent.llm import ToolCall, parse_args, parse_text_tool_calls, to_anthropic, to_openai

MSGS = [
    {"role": "user", "content": "task"},
    {"role": "assistant", "text": "plan", "tool_calls": [ToolCall("1", "read_file", {"path": "a"})]},
    {"role": "tool", "results": [{"id": "1", "name": "read_file", "content": "data"}], "note": "reflect"},
]


def test_anthropic_format():
    out = to_anthropic(MSGS)
    assert out[1]["content"][1]["type"] == "tool_use"
    assert out[2]["role"] == "user"
    assert out[2]["content"][0]["type"] == "tool_result"
    assert out[2]["content"][-1] == {"type": "text", "text": "reflect"}


def test_openai_format():
    out = to_openai(MSGS)
    assert out[1]["tool_calls"][0]["function"]["name"] == "read_file"
    assert out[2] == {"role": "tool", "tool_call_id": "1", "content": "data"}
    assert out[3] == {"role": "user", "content": "reflect"}


def test_parse_args_repairs_common_mistakes():
    assert parse_args('{"a": 1}') == ({"a": 1}, False)
    assert parse_args('{"a": 1,}') == ({"a": 1}, True)            # trailing comma
    assert parse_args("{'a': True}") == ({"a": True}, True)        # python-style dict
    assert parse_args('sure! {"a": 1} done')[0] == {"a": 1}       # extra text
    assert "_invalid_json" in parse_args("nonsense")[0]
    assert "_invalid_json" in parse_args('{"a": 1,}', repair=False)[0]


def test_parse_text_tool_calls():
    text = 'I will read it.\n```json\n{"name": "read_file", "arguments": {"path": "a.py"}}\n```'
    calls = parse_text_tool_calls(text, {"read_file"})
    assert len(calls) == 1 and calls[0].name == "read_file" and calls[0].args == {"path": "a.py"}
    assert parse_text_tool_calls('{"name": "evil", "arguments": {}}', {"read_file"}) == []
    assert parse_text_tool_calls("no json here", {"read_file"}) == []
