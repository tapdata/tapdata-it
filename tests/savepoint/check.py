"""SDL7-H2-r1, SRC-SDL-001 v0.1, SC05.03."""
import json
import re
import sys
from pathlib import Path

EXPECTED = [3, 5, 99]
CASES = {"sdl7_h1-live.json": [1, 2, 99], "sdl7_h3-live.json": [6, 7, 99]}


def missing(rows, expected=EXPECTED):
    return sorted(set(expected) - set(rows))


def check(sample, expected=EXPECTED):
    required = {"source", "target", "IN", "OUT", "marker", "durable", "state"}
    if not isinstance(sample, dict) or not required.issubset(sample):
        raise ValueError("incomplete observation")
    if sample["source"] != expected or sample["target"] != expected:
        raise ValueError("source or target mismatch")
    duplicates = {}
    for phase in ("IN", "OUT"):
        rows = sample[phase]
        if missing(rows, expected) or set(rows) - set(expected):
            raise ValueError(f"{phase}: missing {missing(rows, expected)}, observed {rows}")
        duplicates[phase] = len(rows) - len(expected)
    for field in ("marker", "durable"):
        if not re.fullmatch(r"[0-9A-F]{8}:[0-9A-F]{8}:[0-9A-F]{4}", sample[field]):
            raise ValueError("invalid LSN")
    if sample["durable"] < sample["marker"] or sample["state"] != "running/CDC":
        raise ValueError("cutoff not established")
    return duplicates


if __name__ == "__main__":
    with open(sys.argv[1]) as stream:
        print(json.dumps({"duplicates": check(json.load(stream), CASES.get(Path(stream.name).name, EXPECTED))}))
