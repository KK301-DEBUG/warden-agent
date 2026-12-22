def parse_csv(text: str) -> list[list[str]]:
    """Parse CSV text into rows of fields.

    - fields are separated by commas, rows by \\n or \\r\\n
    - a field may be wrapped in double quotes; it can then contain commas, line breaks
      (kept exactly as written) and quotes written as two double quotes
    - spaces are part of the field
    - a line break at the very end of the text does not start another row
    - an empty line in the middle is a row with one empty field: [""]
    - empty text gives []
    - a quoted field that is never closed raises ValueError
    """
    raise NotImplementedError
