"""Prepare an smb.conf update limited to two named, existing shares."""

import re
import sys
from pathlib import Path

SECTION = re.compile(r"(?m)^[ \t]*\[([^\]\r\n]+)\][ \t]*(?:[#;][^\r\n]*)?$")


def update_share(config, name, changes):
    sections = list(SECTION.finditer(config))
    matching = [index for index, entry in enumerate(sections) if entry.group(1).lower() == name.lower()]
    if len(matching) != 1:
        raise ValueError(f"Expected exactly one section for {name}")

    index = matching[0]
    start = sections[index].end()
    end = sections[index + 1].start() if index + 1 < len(sections) else len(config)
    section = config[start:end]
    if not section.startswith("\n"):
        raise ValueError(f"Expected a line after the heading for {name}")

    for parameter, value in changes.items():
        expression = re.compile(
            rf"(?mi)^([ \t]*){re.escape(parameter)}[ \t]*=[ \t]*([^\r\n]*)$"
        )
        matches = list(expression.finditer(section))
        if len(matches) > 1:
            raise ValueError(f"Duplicate {parameter} in {name}")
        if parameter == "veto files" and matches:
            existing = matches[0].group(2).strip()
            if existing and not (existing.startswith("/") and existing.endswith("/")):
                raise ValueError(f"Unrecognized veto list in {name}")
            if value.strip("/") in existing.split("/"):
                continue
            if existing:
                value = existing + value[1:]
        if matches:
            old = matches[0]
            indentation = old.group(1)
            section = section[:old.start()] + f"{indentation}{parameter} = {value}" + section[old.end():]
        else:
            section = f"\n  {parameter} = {value}" + section

    return config[:start] + section + config[end:]


if __name__ == "__main__":
    path, direct_share, aggregate_share, directory = sys.argv[1:]
    config = Path(path).read_text(encoding="utf-8")
    config = update_share(config, direct_share, {"available": "no"})
    config = update_share(config, aggregate_share, {"veto files": f"/{directory}/", "follow symlinks": "no"})
    sys.stdout.write(config)
