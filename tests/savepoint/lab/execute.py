from run import *
import time, re


def note(db, *msg):
    with open("evidence/" + db + ".txt", "a") as f:
        print(time.time(), *msg, file=f)


def write(db, stmt):
    assert db.startswith("sdl7") and db.replace("_", "").isalnum()
    s = f"USE {db};SET XACT_ABORT ON; SET NOCOUNT ON; " + stmt
    note(db, s)
    o = sql(s).removeprefix(f"Changed database context to '{db}'.").strip()
    note(db, o)
    return o


def commit(ids):
    return (
        "BEGIN TRAN; SELECT @@SPID,CURRENT_TRANSACTION_ID(),SYSUTCDATETIME();"
        + "".join(f"INSERT dbo.T VALUES({i});" for i in ids)
        + "COMMIT;SELECT SYSUTCDATETIME();"
    )


def observe(db):
    return conn("app", f"grep '	{db}sql	' /tmp/observed.tsv |grep -v Heartbeat || true")


def close(db):
    write(db, commit([99]) + "select id from dbo.T order by id;")


def read(db):
    return pg("\\c " + db + "\nselect id from public.t order by id;").splitlines()[1:]
