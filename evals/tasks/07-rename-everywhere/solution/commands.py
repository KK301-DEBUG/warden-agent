import users

# command name -> function name in users.py
COMMANDS = {"show": "get_user"}


def run(command, *args):
    return getattr(users, COMMANDS[command])(*args)
