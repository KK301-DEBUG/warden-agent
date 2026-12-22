from copy import deepcopy

DEFAULTS = {
    "debug": False,
    "plugins": ["core"],
    "server": {"host": "localhost", "port": 8000, "tls": {"enabled": False, "cert": "default.pem"}},
}


def _merge(base, override):
    merged = dict(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = _merge(merged[key], value)
        else:
            merged[key] = value
    return merged


def load_config(user):
    return deepcopy(_merge(DEFAULTS, user))
