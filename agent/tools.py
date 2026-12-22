import shlex

from .safety import check_command

MAX_OUTPUT = 8000

TOOLS = [
    {"name": "list_files",
     "description": "List files under a directory (relative to /workspace).",
     "parameters": {"type": "object", "properties": {
         "path": {"type": "string", "description": "Directory, default '.'"},
         "depth": {"type": "integer", "description": "Max depth, default 2"}},
         "required": []}},
    {"name": "read_file",
     "description": "Read a file with line numbers. Returns up to 400 lines starting at `start`.",
     "parameters": {"type": "object", "properties": {
         "path": {"type": "string"},
         "start": {"type": "integer", "description": "1-based start line"},
         "end": {"type": "integer", "description": "1-based end line (inclusive)"}},
         "required": ["path"]}},
    {"name": "search",
     "description": "Regex search across the repo (ripgrep). Returns file:line:text.",
     "parameters": {"type": "object", "properties": {
         "pattern": {"type": "string"},
         "path": {"type": "string", "description": "Directory or file, default '.'"},
         "glob": {"type": "string", "description": "e.g. '*.py'"}},
         "required": ["pattern"]}},
    {"name": "write_file",
     "description": "Create or overwrite a whole file. Prefer edit_file for existing files.",
     "parameters": {"type": "object", "properties": {
         "path": {"type": "string"}, "content": {"type": "string"}},
         "required": ["path", "content"]}},
    {"name": "edit_file",
     "description": "Replace exactly one occurrence of `old` with `new` in a file. `old` must match "
                    "the file exactly (including indentation) and be unique; include surrounding lines if needed.",
     "parameters": {"type": "object", "properties": {
         "path": {"type": "string"}, "old": {"type": "string"}, "new": {"type": "string"}},
         "required": ["path", "old", "new"]}},
    {"name": "run_command",
     "description": "Run a bash command in /workspace (tests, scripts, git). No internet access.",
     "parameters": {"type": "object", "properties": {
         # No `timeout` here: command + timeout looks like gpt-oss's built-in exec tool, and the
         # model then mixes the two formats and emits invalid JSON. The handler still accepts it.
         "command": {"type": "string", "description": "One bash command line, e.g. 'python -m pytest -q'"}},
         "required": ["command"]}},
    {"name": "finish",
     "description": "Call when the task is complete (tests pass) or truly impossible. "
                    "Summarize what you changed and why.",
     "parameters": {"type": "object", "properties": {"summary": {"type": "string"}},
                    "required": ["summary"]}},
]


class ToolError(Exception):
    pass


def truncate(text: str, limit: int = MAX_OUTPUT) -> str:
    if len(text) <= limit:
        return text
    half = limit // 2
    return f"{text[:half]}\n\n...[{len(text) - limit} chars truncated]...\n\n{text[-half:]}"


def list_files(sb, path=".", depth=2):
    q = shlex.quote(path or ".")  # models sometimes send an empty path
    _, out = sb.exec(f"find {q} -maxdepth {int(depth)} -not -path '*/.git*' "
                     f"-not -path '*/__pycache__*' | sort | head -300")
    return out or "(empty)"


def read_file(sb, path, start=1, end=None):
    start = max(1, int(start or 1))
    end = int(end) if end else start + 399
    q = shlex.quote(path)
    code, out = sb.exec(f"test -f {q} || {{ echo 'no such file: '{q}; exit 1; }}; "
                        f"nl -ba {q} | sed -n '{start},{end}p'")
    if code != 0:
        raise ToolError(out.strip())
    return truncate(out) or "(no lines in that range)"


def search(sb, pattern, path=".", glob=None):
    g = f"-g {shlex.quote(glob)}" if glob else ""
    _, out = sb.exec(f"rg -n --no-heading -S {g} -e {shlex.quote(pattern)} {shlex.quote(path or '.')} | head -100")
    return out or "No matches."


def write_file(sb, path, content):
    sb.write_file(path, content)
    return f"Wrote {len(content.splitlines())} lines to {path}"


def edit_file(sb, path, old, new):
    text = sb.read_file(path)
    n = text.count(old)
    if n == 0:
        raise ToolError("`old` text not found. Re-read the file and copy the text exactly.")
    if n > 1:
        raise ToolError(f"`old` text matches {n} places. Include more surrounding context.")
    sb.write_file(path, text.replace(old, new, 1))
    return f"Edited {path}. The change is saved; verify it by running the tests."


def run_command(sb, command, timeout=120):
    ok, reason = check_command(command)
    if not ok:
        raise ToolError(f"command blocked by safety policy: {reason}")
    code, out = sb.exec(command, timeout=min(int(timeout or 120), 600))
    return f"exit_code={code}\n{truncate(out)}"


LITE_TOOLS = {"read_file", "edit_file", "run_command", "finish"}


def get_tools(tool_set: str = "full") -> list:
    """'lite' = 4 tools only. Fewer choices -> fewer mistakes for small local models."""
    return [t for t in TOOLS if tool_set == "full" or t["name"] in LITE_TOOLS]


HANDLERS = {
    "list_files": list_files, "read_file": read_file, "search": search,
    "write_file": write_file, "edit_file": edit_file, "run_command": run_command,
}


def run_tool(sb, name: str, args: dict) -> str:
    fn = HANDLERS.get(name)
    if fn is None:
        return f"ERROR: unknown tool '{name}'"
    if "_invalid_json" in args:
        return "ERROR: your tool arguments were not valid JSON. Resend the call with valid JSON arguments."
    try:
        return fn(sb, **args)
    except ToolError as e:
        return f"ERROR: {e}"
    except Exception as e:  # bad args, file missing, docker hiccup -> tell the model
        return f"ERROR: {type(e).__name__}: {e}"


def is_failure(output: str) -> bool:
    return output.startswith("ERROR") or (
        output.startswith("exit_code=") and not output.startswith("exit_code=0\n"))
