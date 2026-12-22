"""Run in a freshly provisioned SDL7 lab with execute and snapshot adapters."""

import base64
import gzip
import json
import re
import time
from pathlib import Path

import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from check import check
from execute import write, read, observe, commit
from snapshot import snap


def durable(task, field=b"committedLsn"):
    offsets = []
    for value in task["attrs"]["syncProgress"].values():
        encoded = json.loads(value).get("streamOffset")
        if not encoded:
            continue
        raw = gzip.decompress(base64.b64decode(encoded.removeprefix("_v2_tap_zip_")))
        data = base64.b64decode(raw.removeprefix(b"_tap_encode_"))
        (match,) = re.findall(
            field + rb".{4}([A-F0-9]{8}:[A-F0-9]{8}:[A-F0-9]{4})", data, re.S
        )
        offsets.append(match.decode())
    if len(offsets) != 1:
        raise ValueError("expected one source offset")
    return offsets[0]


def task_for(db, label):
    (task,) = [t for t in snap(label)["tasks"] if t["name"] == db + "-logparser"]
    if (task["status"], task.get("syncStatus")) != ("running", "CDC"):
        raise ValueError("task outside CDC")
    return task


def run(db, workload):
    task_for(db, db + "-before")
    if read(db) or observe(db):
        raise ValueError("dirty lab")
    write(db, "IF EXISTS(SELECT 1 FROM dbo.T) THROW 51000,'dirty source',1;")
    write(db, workload)
    write(db, commit([99]))
    collect(db)


def collect(db, expected=None):
    deadline = time.monotonic() + 120
    source = list(map(int, write(db, "SELECT id FROM dbo.T ORDER BY id;").splitlines()))
    while time.monotonic() < deadline:
        time.sleep(2)
        target = list(map(int, read(db)))
        if 99 not in target:
            continue
        task = task_for(db, db + "-after")
        raw = observe(db)
        Path("evidence", db + ".tsv").write_text(raw + "\n")
        rows = {"IN": [], "OUT": []}
        markers = []
        for line in raw.splitlines():
            _, name, phase, event, offset = line.split("\t", 4)
            if name != db + "sql":
                raise ValueError("wrong stream")
            key = int(re.fullmatch(r"TapInsertRecordEvent:\{id=(\d+)\};", event)[1])
            rows[phase].append(key)
            if phase == "OUT" and key == 99:
                markers.append(re.search(r"committedLsn=([^,}]+)", offset)[1])
        if not markers or durable(task) < max(markers):
            continue
        sample = dict(
            rows,
            source=source,
            target=target,
            marker=max(markers),
            durable=durable(task),
            state="running/CDC",
        )
        Path("evidence", db + "-live.json").write_text(json.dumps(sample, indent=2))
        if expected is None:
            print(db, check(sample))
        elif not (
            source == target == sorted(set(rows["OUT"])) == expected
            and rows["IN"] == rows["OUT"]
        ):
            raise ValueError(sample)
        return
    raise TimeoutError(db)


if __name__ == "__main__":
    run("sdl7_replay_control", commit([3, 5]))
    run(
        "sdl7_replay_savepoint",
        "BEGIN TRAN;INSERT T VALUES(3);SELECT CURRENT_TRANSACTION_ID();"
        "SAVE TRAN s;INSERT T VALUES(4);ROLLBACK TRAN s;SELECT CURRENT_TRANSACTION_ID();"
        "INSERT T VALUES(5);COMMIT;SELECT SYSUTCDATETIME();",
    )
