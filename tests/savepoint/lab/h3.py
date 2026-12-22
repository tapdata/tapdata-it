"""The lab supervisor owns fault injection and restart of the isolated JVM."""

import json
import os
import subprocess
import time

from execute import close, commit, conn, note, observe, read, write
from live import collect, durable, task_for
from run import ns, uid

db = "sdl7_h3"
restart = os.environ["SDL7_RESTART"]
task_for(db, "h3-start")
if read(db) or observe(db):
    raise ValueError("dirty H3 lab")
conn("app", "test ! -e /tmp/h3-hit && touch /tmp/h3-arm")
try:
    write(db, commit([6, 7]))
    for _ in range(40):
        if conn("app", "test -f /tmp/h3-hit && echo hit || true"):
            break
        time.sleep(0.25)
    trace = observe(db)
    if (
        "OUT\tTapInsertRecordEvent:{id=6}" not in trace
        or "id=7}" in trace
        or read(db) != ["6"]
        or not conn("app", "test -f /tmp/h3-hit && echo hit || true")
    ):
        raise ValueError("partial delivery window missed")
    note(db, "before crash", trace)
    task_for(db, "at-hit")
    subprocess.run([restart, "stop", ns, uid], check=True, timeout=90)
finally:
    conn("app", "rm -f /tmp/h3-arm")

stopped = task_for(db, "after-kill")
cutoff = {key: durable(stopped, key.encode()) for key in ("committedLsn", "replayLsn")}
subprocess.run([restart, "start", ns, uid], check=True, timeout=90)
deadline = time.monotonic() + 300
while time.monotonic() < deadline:
    line = conn(
        "app",
        "grep -F '[sdl7_h3sql]' /tmp/ie-2.log | grep -E "
        "'Starting stream read|incremental start succeed' || true",
    )
    if "incremental start succeed" in line:
        offsets = [
            json.loads(x.split("offset: ")[-1])
            for x in line.splitlines()
            if "Starting stream read" in x
        ]
        if len(offsets) != 1 or any(offsets[0][k] != v for k, v in cutoff.items()):
            raise ValueError("restore offset mismatch")
        note(db, "restored", offsets)
        close(db)
        collect(db, [6, 7, 99])
        break
    time.sleep(2)
else:
    raise TimeoutError("no restore")
