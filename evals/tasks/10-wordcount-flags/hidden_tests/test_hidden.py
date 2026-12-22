import pytest

from wordcount import main


@pytest.fixture
def run(tmp_path, capsys):
    f = tmp_path / "in.txt"
    f.write_text("the cat The dog the cat bird", encoding="utf-8")

    def _run(*flags):
        assert main([str(f), *flags]) == 0
        return capsys.readouterr().out.splitlines()
    return _run


def test_default_is_sorted_and_case_sensitive(run):
    assert run() == ["cat 2", "the 2", "The 1", "bird 1", "dog 1"]


def test_ignore_case(run):
    assert run("--ignore-case") == ["the 3", "cat 2", "bird 1", "dog 1"]


def test_top(run):
    assert run("--top", "2") == ["cat 2", "the 2"]


def test_both(run):
    assert run("--top", "1", "--ignore-case") == ["the 3"]


def test_top_larger_than_output(run):
    assert len(run("--top", "50")) == 5


@pytest.mark.parametrize("bad", ["0", "-3", "abc"])
def test_bad_top(run, bad):
    with pytest.raises(SystemExit) as e:
        run(f"--top={bad}")
    assert e.value.code == 2
