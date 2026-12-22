from pathlib import Path

import users
from commands import run
from greeter import greet


def test_new_name():
    assert users.get_user(2) == "linus"
    assert users.get_user(99) is None


def test_callers_still_work():
    assert greet(1) == "Hello, ada!"
    assert greet(99) == "Hello, stranger!"


def test_name_used_as_string():
    assert run("show", 2) == "linus"


def test_old_name_is_gone():
    root = Path(users.__file__).parent
    for name in ("users.py", "greeter.py", "commands.py"):
        assert "get_usr" not in (root / name).read_text()
