from urllib.parse import quote


def content_disposition_attachment(filename: str) -> str:
    """RFC 5987 — поддержка кириллицы и других non-ASCII имён файлов."""
    ascii_fallback = "".join(
        char if char.isascii() and char not in {'"', "\\"} else "_"
        for char in filename
    )
    if not ascii_fallback.endswith(".xlsx") or ascii_fallback.strip("._") == "":
        ascii_fallback = "export.xlsx"

    encoded = quote(filename, safe="")
    return f"attachment; filename=\"{ascii_fallback}\"; filename*=UTF-8''{encoded}"
