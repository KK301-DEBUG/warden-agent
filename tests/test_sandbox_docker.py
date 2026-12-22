import pytest

docker = pytest.importorskip("docker")
IMAGE = "coding-agent-sandbox:latest"


def _docker_ready():
    try:
        docker.from_env().images.get(IMAGE)
        return True
    except Exception:
        return False


pytestmark = pytest.mark.skipif(not _docker_ready(), reason="Docker or sandbox image not available")


def test_sandbox_roundtrip_and_isolation(tmp_path):
    from sandbox.manager import Sandbox
    (tmp_path / "a.py").write_bytes(b"x = 1\n")
    with Sandbox(image=IMAGE) as sb:
        sb.start(str(tmp_path))
        assert sb.read_file("a.py") == "x = 1\n"

        sb.write_file("pkg/b.txt", "hi")
        assert sb.exec("cat pkg/b.txt") == (0, "hi")
        assert "pkg/b.txt" in sb.diff()

        # no network
        code, _ = sb.exec("python3 -c \"import urllib.request;"
                          "urllib.request.urlopen('https://example.com', timeout=3)\"")
        assert code != 0

        # timeouts work
        code, out = sb.exec("sleep 10", timeout=1)
        assert code == 124

        # not root
        assert sb.exec("id -u")[1].strip() == "1000"

        # path escape blocked
        with pytest.raises(ValueError):
            sb.write_file("../etc/evil", "x")
