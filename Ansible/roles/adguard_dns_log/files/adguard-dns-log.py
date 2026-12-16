#!/usr/bin/python3
"""Read only selected fields from the root-owned AdGuard query log."""
import base64
import binascii
import ipaddress
import json
import os
from pathlib import Path
import re
import tempfile


CURSOR = Path("/var/lib/homelab-dns/cursor.json")
OUTPUT = Path("/var/log/homelab-dns/query.ndjson")
CODES = {0: "NOERROR", 1: "FORMERR", 2: "SERVFAIL", 3: "NXDOMAIN", 4: "NOTIMP", 5: "REFUSED"}
READ_LIMIT = 4 * 1024 * 1024
BOOTSTRAP_BYTES = 128 * 1024
OUTPUT_LIMIT = 8 * 1024 * 1024


def response_code(event):
    if event.get("Result", {}).get("IsFiltered") is True:
        return "FILTERED"
    answer = base64.b64decode(event.get("Answer", ""), validate=True)
    return CODES.get(answer[3] & 15, f"RCODE_{answer[3] & 15}") if len(answer) >= 12 else "UNKNOWN"


def sanitize(line):
    try:
        event = json.loads(line)
        client = str(ipaddress.ip_address(event["IP"]))
        domain = event["QH"].rstrip(".").lower()
        query_type = event["QT"]
        timestamp = event["T"]
        if not re.fullmatch(r"[a-z0-9_.*-]{1,253}", domain):
            return None
        if not re.fullmatch(r"[A-Z0-9]{1,16}", query_type):
            return None
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}T[\d:.]+(?:Z|[+-]\d{2}:\d{2})", timestamp):
            return None
        return json.dumps({
            "client": client, "domain": domain, "query_type": query_type,
            "result": response_code(event), "queried_at": timestamp,
        }, ensure_ascii=True)
    except (AttributeError, KeyError, TypeError, ValueError, binascii.Error):
        return None


def read_segment(path, cursor, initial):
    with path.open("rb") as source:
        stat = os.fstat(source.fileno())
        inode = [stat.st_dev, stat.st_ino]
        offset = cursor["offset"] if cursor["inode"] == inode else 0
        if initial:
            offset = max(0, stat.st_size - BOOTSTRAP_BYTES)
        source.seek(offset if offset <= stat.st_size else 0)
        if initial and offset > 0:
            source.readline()
        boundary = source.tell() + READ_LIMIT
        records = []
        while source.tell() < boundary:
            start = source.tell()
            line = source.readline()
            if not line:
                break
            if not line.endswith(b"\n"):
                source.seek(start)
                break
            record = sanitize(line)
            if record:
                records.append(record)
        return records, {"inode": inode, "offset": source.tell()}, source.tell() >= stat.st_size


def write_cursor(cursor):
    with tempfile.NamedTemporaryFile(mode="w", dir=CURSOR.parent, delete=False) as handle:
        temp = Path(handle.name)
        try:
            json.dump(cursor | {"version": 2}, handle)
            handle.flush()
            os.replace(temp, CURSOR)
        finally:
            temp.unlink(missing_ok=True)


def main():
    source = Path(json.loads(Path("/etc/adguard-dns-log.json").read_text())["source"])
    if not source.is_file():
        return
    cursor = json.loads(CURSOR.read_text()) if CURSOR.exists() else {"inode": [], "offset": 0}
    initial = cursor.get("version") is None and (not OUTPUT.exists() or OUTPUT.stat().st_size == 0)
    records = []
    current = source.stat()
    if not initial and cursor["inode"] != [current.st_dev, current.st_ino]:
        previous = source.with_name(source.name + ".1")
        if previous.is_file():
            stat = previous.stat()
            if cursor["inode"] == [stat.st_dev, stat.st_ino]:
                records, cursor, finished = read_segment(previous, cursor, False)
                if finished:
                    more, cursor, _ = read_segment(source, cursor, False)
                    records.extend(more)
            else:
                records, cursor, _ = read_segment(source, cursor, False)
        else:
            records, cursor, _ = read_segment(source, cursor, False)
    else:
        records, cursor, _ = read_segment(source, cursor, initial)
    if OUTPUT.exists() and OUTPUT.stat().st_size >= OUTPUT_LIMIT:
        os.replace(OUTPUT, OUTPUT.with_suffix(".ndjson.1"))
    with OUTPUT.open("a", encoding="utf-8") as output:
        if records:
            output.write("\n".join(records) + "\n")
    write_cursor(cursor)


if __name__ == "__main__":
    main()
