"""SDL7-H2-r1, SRC-SDL-001 v0.1, SC05.03."""
import json
import re
import sys

EXPECTED = [3, 5, 99]


def missing(rows):
    return sorted(set(EXPECTED) - set(rows))


def check(sample):
    if sample["source"] != EXPECTED or sample["target"] != EXPECTED:
        raise ValueError("source or target mismatch")
    duplicates = {}
    for phase in ("IN", "OUT"):
        rows = sample[phase]
        if missing(rows) or set(rows) - set(EXPECTED):
            raise ValueError(f"{phase}: missing {missing(rows)}, observed {rows}")
        duplicates[phase] = len(rows) - len(EXPECTED)
    for field in ("marker", "durable"):
        if not re.fullmatch(r"[0-9A-F]{8}:[0-9A-F]{8}:[0-9A-F]{4}", sample[field]):
            raise ValueError("invalid LSN")
    if sample["durable"] < sample["marker"] or sample["state"] != "running/CDC":
        raise ValueError("cutoff not established")
    return duplicates


if __name__ == "__main__":
    with open(sys.argv[1]) as stream:
        print(json.dumps({"duplicates": check(json.load(stream))}))
