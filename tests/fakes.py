import shlex

from agent.llm import LLMResponse, ToolCall


class FakeSandbox:
    def __init__(self, files=None):
        self.files = dict(files or {})
        self.commands = []

    def read_file(self, path):
        if path not in self.files:
            raise FileNotFoundError(path)
        return self.files[path]

    def write_file(self, path, content):
        self.files[path] = content

    def exec(self, cmd, timeout=None):
        self.commands.append(cmd)
        if cmd.startswith("test -e "):                     # used by guardrails
            return (0 if shlex.split(cmd)[2] in self.files else 1), ""
        return 0, "ok"

    def diff(self):
        return "fake diff"


class ScriptedLLM:
    model = "scripted"

    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []

    def chat(self, system, messages, tools):
        self.calls.append(messages)
        return self.responses.pop(0)


def call(name, **args):
    return ToolCall(id=f"id-{name}", name=name, args=args)


def resp(*calls, text=""):
    return LLMResponse(text=text, tool_calls=list(calls), input_tokens=10, output_tokens=5)
