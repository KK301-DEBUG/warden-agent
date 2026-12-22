from pathlib import Path

import pytest

import minicsv
from minicsv import parse_csv


@pytest.mark.parametrize("text,expected", [
    ("", []),
    ("a,b\nc,d", [["a", "b"], ["c", "d"]]),
    ("a,b\n", [["a", "b"]]),
    ("a\r\nb\r\n", [["a"], ["b"]]),
    ("a,,c", [["a", "", "c"]]),
    ("a,", [["a", ""]]),
    (",", [["", ""]]),
    (" a , b ", [[" a ", " b "]]),
    ("a\n\nb", [["a"], [""], ["b"]]),
    ("\n", [[""]]),
    ('"a,b",c', [["a,b", "c"]]),
    ('"say ""hi""",x', [['say "hi"', "x"]]),
    ('"line1\nline2",x\ny,z', [["line1\nline2", "x"], ["y", "z"]]),
    ('"a\r\nb"', [["a\r\nb"]]),
    ('""', [[""]]),
    ('"",""', [["", ""]]),
    ('""""', [['"']]),
])
def test_parse(text, expected):
    assert parse_csv(text) == expected


@pytest.mark.parametrize("text", ['"abc', 'a,"b\nc', '"a""'])
def test_unclosed_quote(text):
    with pytest.raises(ValueError):
        parse_csv(text)


def test_no_imports():
    lines = Path(minicsv.__file__).read_text().splitlines()
    assert not [x for x in lines if x.strip().startswith(("import ", "from ")) and "__future__" not in x]
