import subprocess as sp, json, sys, base64, os

ns = os.environ["SDL7_NAMESPACE"]
if not ns.startswith("sdl7-nightly-"):
    raise ValueError("disposable SDL7 lab required")
k = ["kubectl", "-n", ns]
uid = sp.check_output(
    k + ["get", "pod", "lab7", "-o", "jsonpath={.metadata.uid}"]
).decode()
if not uid or uid != os.environ["SDL7_POD_UID"]:
    raise ValueError("wrong lab")
os.makedirs("evidence", exist_ok=True)


def conn(c, cmd, data=""):
    return (
        sp.check_output(
            k + ["exec", "-i", "lab7", "-c", c, "--", "sh", "-c", cmd],
            input=data.encode(),
        )
        .decode()
        .strip()
    )


def sql(s):
    return conn(
        "sql",
        'export SQLCMDPASSWORD="$MSSQL_SA_PASSWORD"; /opt/mssql-tools*/bin/sqlcmd -C -S localhost -U sa -b -W -h -1',
        s + "\nGO\n",
    )


def pg(s):
    return conn("pg", "psql -U postgres -At -v ON_ERROR_STOP=1", s)
