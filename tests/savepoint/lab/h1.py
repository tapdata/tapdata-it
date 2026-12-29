from execute import *
from live import collect, task_for

task_for("sdl7_h1", "h1-start")
db = "sdl7_h1"
p = sp.Popen(
    k
    + [
        "exec",
        "-i",
        "lab7",
        "-c",
        "sql",
        "--",
        "sh",
        "-c",
        'export SQLCMDPASSWORD="$MSSQL_SA_PASSWORD"; /opt/mssql-tools*/bin/sqlcmd -C -S localhost -U sa -b -W -h -1',
    ],
    stdin=sp.PIPE,
    stdout=sp.PIPE,
    stderr=sp.STDOUT,
    text=True,
)
a = "USE sdl7_h1;SET NOCOUNT ON;BEGIN TRAN;INSERT T VALUES(1);SELECT @@SPID,CURRENT_TRANSACTION_ID(),SYSUTCDATETIME();\nGO\n"
try:
    note(db, a)
    p.stdin.write(a)
    p.stdin.flush()
    probe = "SET NOCOUNT ON;SELECT id FROM sdl7_h1.dbo.T WITH (NOLOCK) WHERE id=1;"
    for i in range(15):
        if sql(probe) == "1":
            break
        time.sleep(0.5)
    else:
        raise RuntimeError("A not visible")
    note(db, "dirty probe id=1 before B")
    write(db, commit([2]))
    deadline = time.monotonic() + 120
    while time.monotonic() < deadline:
        raw = observe(db)
        if "OUT\tTapInsertRecordEvent:{id=2}" in raw:
            break
        time.sleep(0.5)
    else:
        raise RuntimeError("B not delivered while A open")
    note(db, "Before A commit", raw)
    assert "id=1}" not in raw
    cmd = "SELECT @@SPID,CURRENT_TRANSACTION_ID(),@@TRANCOUNT,SYSUTCDATETIME();COMMIT;SELECT SYSUTCDATETIME();\nGO\n"
    note(db, cmd)
    out = p.communicate(cmd, timeout=20)[0]
    note(db, out)
    assert p.returncode == 0
    close(db)
    collect(db, [1, 2, 99])
finally:
    if p.poll() is None:
        p.communicate("ROLLBACK;\nGO\n", timeout=10)
