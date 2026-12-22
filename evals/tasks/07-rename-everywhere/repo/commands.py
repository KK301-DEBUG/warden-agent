import users

# command name -> function name in users.py
COMMANDS = {"show": "get_usr"}


def run(command, *args):
    return getattr(users, COMMANDS[command])(*args)
