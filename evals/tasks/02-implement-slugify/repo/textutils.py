def slugify(text: str) -> str:
    """Convert text to a URL slug.

    - lowercase
    - only a-z and 0-9 kept; every other run of characters becomes a single hyphen
    - no leading/trailing hyphens

    'Hello, World!' -> 'hello-world'
    """
    raise NotImplementedError
