from users import get_user as lookup


def greet(user_id):
    name = lookup(user_id)
    return f"Hello, {name}!" if name else "Hello, stranger!"
