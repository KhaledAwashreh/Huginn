"""Extract the public search configuration from the YC directory HTML."""

import json
import re
from html.parser import HTMLParser

_ASSIGNMENT = re.compile(r"\bwindow\.AlgoliaOpts\s*=\s*")


class _InlineScripts(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.scripts: list[str] = []
        self._collect = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "script":
            self._collect = not any(name == "src" for name, _ in attrs)

    def handle_endtag(self, tag: str) -> None:
        if tag == "script":
            self._collect = False

    def handle_data(self, data: str) -> None:
        if self._collect:
            self.scripts.append(data)


def parse_published_yc_key(html: str, *, expected_app: str) -> str:
    parser = _InlineScripts()
    parser.feed(html)
    parser.close()
    assignments = [
        (script, match.end())
        for script in parser.scripts
        for match in _ASSIGNMENT.finditer(script)
    ]
    if len(assignments) != 1:
        raise ValueError("YC public directory key is missing or ambiguous")
    [(script, start)] = assignments
    try:
        options, end = json.JSONDecoder().raw_decode(script, start)
    except json.JSONDecodeError:
        raise ValueError("YC public directory configuration is malformed") from None

    suffix = script[end:].lstrip()
    if (
        (suffix and not suffix.startswith(";"))
        or not isinstance(options, dict)
        or options.get("app") != expected_app
    ):
        raise ValueError("YC public directory configuration is unexpected")
    key = options.get("key")
    if (
        not isinstance(key, str)
        or not 1 <= len(key) <= 4096
        or not key.isascii()
        or any(character.isspace() for character in key)
    ):
        raise ValueError("YC public directory key is malformed")
    return key
