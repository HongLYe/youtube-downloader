"""Validate requested subtitle language codes."""

import re


def parse_subtitle_languages(value: str) -> list[str]:
    result = []
    for item in value.split(","):
        code = item.strip()
        if not re.fullmatch(r"[A-Za-z]{2,3}(?:-[A-Za-z0-9]{2,8})*", code):
            raise ValueError("Enter comma-separated language codes, such as en, fr, or en-US.")
        if code not in result:
            result.append(code)
    return result
