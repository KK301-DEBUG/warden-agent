"""Repo map (cheap codebase overview) + context compaction."""

REPO_MAP_SCRIPT = r'''
import ast, os
SKIP = {".git", "node_modules", ".venv", "venv", "__pycache__", ".pytest_cache"}
out = []
for root, dirs, files in os.walk("."):
    dirs[:] = sorted(d for d in dirs if d not in SKIP)
    for f in sorted(files):
        p = os.path.join(root, f)[2:]
        out.append(p)
        if not f.endswith(".py"):
            continue
        try:
            tree = ast.parse(open(p, encoding="utf-8", errors="replace").read())
        except Exception:
            continue
        for n in tree.body:
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
                out.append(f"    def {n.name}({', '.join(a.arg for a in n.args.args)})")
            elif isinstance(n, ast.ClassDef):
                out.append(f"    class {n.name}")
                for m in n.body:
                    if isinstance(m, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        out.append(f"        def {m.name}({', '.join(a.arg for a in m.args.args)})")
print("\n".join(out))
'''


def build_repo_map(sb, limit: int = 6000) -> str:
    _, out = sb.exec("python3 - <<'PYEOF'\n" + REPO_MAP_SCRIPT + "\nPYEOF", timeout=60)
    if len(out) > limit:
        out = out[:limit] + "\n...[repo map truncated]"
    return out


def compact(messages: list, keep_last: int = 8, max_old: int = 300) -> list:
    """Shrink old tool outputs. Never removes messages, so tool_call/result pairs stay valid."""
    cutoff = len(messages) - keep_last
    out = []
    for i, m in enumerate(messages):
        if m["role"] == "tool" and i < cutoff:
            m = {**m, "results": [
                {**r, "content": r["content"][:max_old]
                 + ("\n...[old output truncated]" if len(r["content"]) > max_old else "")}
                for r in m["results"]]}
        out.append(m)
    return out
