DEFAULTS = {
    "debug": False,
    "plugins": ["core"],
    "server": {"host": "localhost", "port": 8000, "tls": {"enabled": False, "cert": "default.pem"}},
}


def load_config(user):
    config = DEFAULTS
    config.update(user)
    return config
