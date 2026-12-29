#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
python3 -B -m unittest -v test_case
export MSSQL_SA_PASSWORD="Az9!$(openssl rand -hex 20)"
container=$(docker run --rm -d -e ACCEPT_EULA=Y -e MSSQL_SA_PASSWORD mcr.microsoft.com/mssql/server:2022-latest)
trap 'docker stop "$container" >/dev/null' EXIT
export SQLCMDPASSWORD="$MSSQL_SA_PASSWORD"
client=$(docker exec "$container" sh -c 'for f in /opt/mssql-tools*/bin/sqlcmd; do
  if test -x "$f"; then echo "$f"; exit 0; fi
done; exit 1') || { echo "sqlcmd not found" >&2; exit 1; }
sqlcmd() {
  docker exec -i -e SQLCMDPASSWORD "$container" "$client" -S localhost -U sa -C -b -l 8 -h -1 -W "$@"
}
for i in {1..60}; do
  if sqlcmd -Q 'SELECT 1' >/dev/null 2>&1; then break; fi
  if (( i == 60 )); then echo 'SQL Server readiness timed out' >&2; exit 1; fi
  sleep 2
done
for mode in 0 1; do
  sqlcmd -Q "CREATE DATABASE sample$mode"
  sqlcmd -d "sample$mode" -Q 'CREATE TABLE dbo.T(id int PRIMARY KEY)'
  sqlcmd -d "sample$mode" -v Savepoint="$mode" < workload.sql > "source-$mode.txt"
  awk -v db="sample$mode" -f normalize.awk "source-$mode.txt" > "source-$mode.ids"
  diff -u <(printf '3\n5\n99\n') "source-$mode.ids"
done
