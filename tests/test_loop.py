from agent.loop import Agent
from tests.fakes import FakeSandbox, ScriptedLLM, call, resp


def test_agent_edits_and_finishes():
    sb = FakeSandbox({"m.py": "return a - b"})
    llm = ScriptedLLM([
        resp(call("edit_file", path="m.py", old="a - b", new="a + b"), text="Fix operator"),
        resp(call("finish", summary="fixed subtraction bug")),
    ])
    events = []
    res = Agent(llm, sb, on_event=events.append).run("fix add")
    assert res.status == "finished"
    assert res.summary == "fixed subtraction bug"
    assert sb.files["m.py"] == "return a + b"
    assert res.steps == 2
    assert events[0]["type"] == "start" and events[-1]["type"] == "done"


def test_agent_stops_at_max_steps():
    llm = ScriptedLLM([resp(call("list_files")) for _ in range(3)])
    res = Agent(llm, FakeSandbox(), max_steps=3).run("loop forever")
    assert res.status == "max_steps"


def test_agent_nudges_when_no_tool_calls():
    llm = ScriptedLLM([resp(text="thinking..."), resp(call("finish", summary="done"))])
    res = Agent(llm, FakeSandbox()).run("t")
    assert res.status == "finished"
    assert llm.calls[1][-1]["role"] == "user"   # nudge was added


def test_reflection_after_three_failures():
    bad = lambda: resp(call("edit_file", path="missing.py", old="a", new="b"))
    llm = ScriptedLLM([bad(), bad(), bad(), resp(call("finish", summary="gave up"))])
    events = []
    Agent(llm, FakeSandbox(), on_event=events.append).run("t")
    assert any(e["type"] == "reflect" for e in events)


def test_llm_exception_is_caught():
    class Boom:
        model = "x"
        def chat(self, *a):
            raise RuntimeError("api down")
    res = Agent(Boom(), FakeSandbox()).run("t")
    assert res.status == "error" and "api down" in res.summary
