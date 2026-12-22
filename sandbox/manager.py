"""Docker sandbox: one isolated container per agent run."""
import io
import posixpath
import shlex
import tarfile
import time
from pathlib import Path

import docker

WORKDIR = "/workspace"
SKIP_DIRS = {".git", "node_modules", ".venv", "venv", "__pycache__", ".mypy_cache", ".pytest_cache"}
AGENT_UID = 1000


class Sandbox:
    def __init__(self, image="coding-agent-sandbox:latest", mem="1g", cpus=1.0,
                 network=False, timeout=120):
        self.client = docker.from_env()
        self.image, self.mem, self.cpus = image, mem, cpus
        self.network, self.timeout = network, timeout
        self.container = None

    # ---- lifecycle -------------------------------------------------------
    def start(self, repo_dir: str):
        self.container = self.client.containers.run(
            self.image, ["sleep", "infinity"], detach=True,
            mem_limit=self.mem, memswap_limit=self.mem,       # no swap
            nano_cpus=int(self.cpus * 1e9),
            pids_limit=256,                                    # stops fork bombs
            network_disabled=not self.network,                 # no internet
            cap_drop=["ALL"],                                  # no Linux capabilities
            security_opt=["no-new-privileges"],
            user="agent", working_dir=WORKDIR,
            labels={"app": "coding-agent"},
        )
        self.copy_in(repo_dir)
        # Baseline commit so we can produce a clean diff at the end.
        self.exec("git init -q && git add -A && "
                  "git -c user.email=agent@local -c user.name=agent "
                  "commit -qm base --allow-empty", timeout=60)
        return self

    def stop(self):
        if self.container:
            try:
                self.container.remove(force=True)
            finally:
                self.container = None

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.stop()

    # ---- operations ------------------------------------------------------
    def exec(self, cmd: str, timeout: int | None = None) -> tuple[int, str]:
        t = int(timeout or self.timeout)
        res = self.container.exec_run(
            ["timeout", "-k", "5", str(t), "bash", "-c", cmd],
            workdir=WORKDIR, user="agent",
            environment={"HOME": "/home/agent", "PYTHONDONTWRITEBYTECODE": "1"},
        )
        out = (res.output or b"").decode("utf-8", "replace")
        if res.exit_code == 124:
            out += f"\n[timed out after {t}s]"
        return res.exit_code, out

    def read_file(self, path: str) -> str:
        code, out = self.exec(f"cat -- {shlex.quote(path)}", timeout=30)
        if code != 0:
            raise FileNotFoundError(out.strip() or path)
        return out

    def write_file(self, path: str, content: str):
        full = posixpath.normpath(posixpath.join(WORKDIR, path))
        if not full.startswith(WORKDIR + "/"):
            raise ValueError(f"path escapes workspace: {path}")
        directory, name = posixpath.split(full)
        self.exec(f"mkdir -p {shlex.quote(directory)}", timeout=30)
        data = content.encode("utf-8")
        buf = io.BytesIO()
        with tarfile.open(fileobj=buf, mode="w") as tar:
            info = tarfile.TarInfo(name)
            info.size, info.mode, info.mtime = len(data), 0o644, int(time.time())
            info.uid = info.gid = AGENT_UID
            tar.addfile(info, io.BytesIO(data))
        self.container.put_archive(directory, buf.getvalue())

    def copy_in(self, src: str, dest: str = WORKDIR):
        if dest != WORKDIR:
            self.exec(f"mkdir -p {shlex.quote(dest)}", timeout=30)

        def _filter(ti: tarfile.TarInfo):
            if any(part in SKIP_DIRS for part in Path(ti.name).parts):
                return None
            ti.uid = ti.gid = AGENT_UID
            ti.uname = ti.gname = "agent"
            return ti

        buf = io.BytesIO()
        with tarfile.open(fileobj=buf, mode="w") as tar:
            tar.add(src, arcname=".", filter=_filter)
        self.container.put_archive(dest, buf.getvalue())

    def diff(self) -> str:
        _, out = self.exec("git add -A && git diff --cached HEAD", timeout=60)
        return out
