def to_cents(price: str) -> int:
    return int(float(price) * 100)


def format_cents(cents: int) -> str:
    return f"{cents // 100}.{cents % 100:02d}"
