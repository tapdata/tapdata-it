from execute import write, read, note, observe, commit
from concurrent.futures import ThreadPoolExecutor, as_completed
import time, sys, traceback


def tx(body):
    return (
        "BEGIN TRAN;SELECT @@SPID,CURRENT_TRANSACTION_ID(),SYSUTCDATETIME();"
        + body
        + ";COMMIT;SELECT SYSUTCDATETIME();"
    )


def sample(db, expected, label):
    rows = list(map(int, read(db)))
    raw = observe(db)
    with open(f"evidence/{db}{label}.tsv", "w") as f:
        f.write(raw + "\n")
    missing = sorted(set(expected) - set(rows))
    extra = sorted(set(rows) - set(expected))
    events = {"IN": [], "OUT": []}
    for line in raw.splitlines():
        _, name, phase, event, _offset = line.split("\t", 4)
        if name != db + "sql" or phase not in events or not event:
            raise ValueError("unexpected observation")
        events[phase].append(event)
    note(
        db,
        label,
        "target",
        rows,
        "missing",
        missing,
        "extra",
        extra,
        "sample",
        time.time(),
    )
    print(
        db,
        label,
        "target",
        len(rows),
        "99",
        99 in rows,
        "missing",
        len(missing),
        missing[:8],
        "extra",
        len(extra),
        extra[:8],
        "IN/OUT",
        *[len(v) for v in events.values()],
        flush=True,
    )
    return rows == expected and events["IN"] == events["OUT"] and bool(events["IN"])


def experiment(db):
    n = int(db[-1])
    control = "_c" in db
    if read(db):
        raise ValueError("target populated")
    write(db, "IF EXISTS(SELECT 1 FROM dbo.T) THROW 51000,'source populated',1;")
    if n in (4, 5):
        write(db, commit([1, 2]))
    if n == 4:
        write(
            db,
            tx(
                "DELETE dbo.T WHERE id=1;INSERT dbo.T VALUES(11)"
                if control
                else "UPDATE dbo.T SET id=11 WHERE id=1"
            ),
        )
        expected = [2, 11, 99]
    elif n == 5:
        if control:
            write(db, tx("DELETE dbo.T WHERE id=1"))
            write(db, commit([1, 3]))
        else:
            write(
                db,
                tx(
                    "DELETE dbo.T WHERE id=1;INSERT dbo.T VALUES(1);INSERT dbo.T VALUES(3)"
                ),
            )
        expected = [1, 2, 3, 99]
    else:
        body = (
            "DECLARE @i int=1001;WHILE @i<=5096 BEGIN INSERT dbo.T VALUES(@i);SET @i+=1;END"
            if control
            else "WITH d(i) AS (SELECT i FROM (VALUES(0),(1),(2),(3),(4),(5),(6),(7)) x(i)) "
            "INSERT dbo.T SELECT 1001+a.i+8*b.i+64*c.i+512*e.i FROM d a CROSS JOIN d b CROSS JOIN d c CROSS JOIN d e"
        )
        write(db, tx(body))
        expected = [99, *range(1001, 5097)]
    write(db, commit([99]))
    start = time.monotonic()
    note(db, "sentinel acknowledged", time.time())
    source = list(map(int, write(db, "SELECT id FROM dbo.T ORDER BY id;").splitlines()))
    note(db, "expected", expected, "source_match", source == expected)
    if n == 6:
        pages = int(
            write(
                db,
                "SELECT SUM(in_row_data_page_count) FROM sys.dm_db_partition_stats WHERE object_id=OBJECT_ID('dbo.T') AND index_id=1;",
            )
        )
        note(db, "pages", pages)
    time.sleep(max(0, start + 15 - time.monotonic()))
    sample(db, expected, "_early")
    time.sleep(max(0, start + 120 - time.monotonic()))
    ok = sample(db, expected, "")
    return ok and source == expected and (n != 6 or pages > 1)


if __name__ == "__main__":
    allowed = [f"sdl7_{kind}{i}" for i in (4, 5, 6) for kind in "rc"]
    selected = sys.argv[1:] or allowed
    if len(set(selected)) != len(selected) or set(selected) - set(allowed):
        raise SystemExit("invalid database selection")
    failed = []
    with ThreadPoolExecutor(max_workers=6) as pool:
        jobs = {pool.submit(experiment, db): db for db in selected}
        for job in as_completed(jobs):
            try:
                if job.result():
                    continue
            except Exception:
                traceback.print_exc()
            failed.append(jobs[job])
    if failed:
        raise SystemExit("Review " + str(failed))
