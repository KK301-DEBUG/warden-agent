from copy import deepcopy

import pytest

import config
from config import load_config

ORIGINAL = {
    "debug": False,
    "plugins": ["core"],
    "server": {"host": "localhost", "port": 8000, "tls": {"enabled": False, "cert": "default.pem"}},
}


@pytest.fixture(autouse=True)
def fresh_defaults(monkeypatch):
    monkeypatch.setattr(config, "DEFAULTS", deepcopy(ORIGINAL))


def test_deep_merge():
    c = load_config({"server": {"tls": {"enabled": True}}})
    assert c["server"] == {"host": "localhost", "port": 8000,
                           "tls": {"enabled": True, "cert": "default.pem"}}


def test_no_leak_between_calls():
    load_config({"debug": True, "server": {"port": 1}})
    assert load_config({}) == ORIGINAL


def test_lists_and_none_replace():
    c = load_config({"plugins": ["a", "b"], "server": {"tls": None}})
    assert c["plugins"] == ["a", "b"]
    assert c["server"]["tls"] is None


def test_dict_replaces_plain_value():
    assert load_config({"debug": {"level": 2}})["debug"] == {"level": 2}


def test_new_keys():
    assert load_config({"extra": {"a": 1}})["extra"] == {"a": 1}


def test_changing_the_result_is_safe():
    user = {"plugins": ["mine"], "extra": {"a": [1]}}
    c = load_config(user)
    c["plugins"].append("x")
    c["extra"]["a"].append(2)
    c["server"]["tls"]["enabled"] = True
    load_config({})["plugins"].append("y")
    assert user == {"plugins": ["mine"], "extra": {"a": [1]}}
    assert config.DEFAULTS == ORIGINAL
