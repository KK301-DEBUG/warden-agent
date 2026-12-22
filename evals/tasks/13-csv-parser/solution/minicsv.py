def parse_csv(text: str) -> list[list[str]]:
    """Parse CSV text into rows of fields. See the task for the full rules."""
    rows, row, field = [], [], []
    quoted = False
    i = 0
    while i < len(text):
        ch = text[i]
        if quoted:
            if ch != '"':
                field.append(ch)
            elif text[i + 1:i + 2] == '"':
                field.append('"')
                i += 1
            else:
                quoted = False
        elif ch == '"' and not field:
            quoted = True
        elif ch == ",":
            row.append("".join(field))
            field = []
        elif ch == "\n" or text[i:i + 2] == "\r\n":
            rows.append(row + ["".join(field)])
            row, field = [], []
            i += ch == "\r"
        else:
            field.append(ch)
        i += 1
    if quoted:
        raise ValueError("quoted field is never closed")
    if text and not text.endswith("\n"):
        rows.append(row + ["".join(field)])
    return rows
