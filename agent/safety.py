"""Defense in depth. The real security boundary is the sandbox; this just
blocks obviously destructive commands early and gives the model clear feedback."""
import re

DENYLIST = [
    (r"\brm\s+-\w+\s+(/|~)(\s|$)", "recursive delete of root/home"),
    (r":\(\)\s*\{\s*:\|:\s*&\s*\}\s*;\s*:", "fork bomb"),
    (r"\b(mkfs|shutdown|reboot|halt|poweroff)\b", "system-level command"),
    (r"\b(curl|wget)\b[^|]*\|\s*(ba|z)?sh\b", "piping remote script to shell"),
    (r"\bdd\s+if=", "raw disk write"),
    (r"\bchmod\s+-R\s+777\s+/(\s|$)", "chmod root"),
]


def check_command(cmd: str) -> tuple[bool, str]:
    for pattern, reason in DENYLIST:
        if re.search(pattern, cmd):
            return False, reason
    return True, ""
