#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
python3 -B -m unittest -v test_case
export MSSQL_SA_PASSWORD="Az9!$(openssl rand -hex 20)"
container=$(docker run --rm -d -e ACCEPT_EULA=Y -e MSSQL_SA_PASSWORD mcr.microsoft.com/mssql/server:2022-latest)
trap 'docker stop "$container" >/dev/null' EXIT
export SQLCMDPASSWORD="$MSSQL_SA_PASSWORD"
sqlcmd() {
  docker exec -i -e SQLCMDPASSWORD "$container" /opt/mssql-tools18/bin/sqlcmd -S localhost -U sa -C -b -l 3 -h -1 -W "$@"
}
for i in {1..60}; do
  if sqlcmd -Q 'SELECT @@VERSION' 2>/dev/null; then break; fi
  sleep 2
done
for mode in 0 1; do
  sqlcmd -Q "CREATE DATABASE sample$mode"
  sqlcmd -d "sample$mode" -Q 'CREATE TABLE dbo.T(id int PRIMARY KEY)'
  sqlcmd -d "sample$mode" -v Savepoint="$mode" < workload.sql > "source-$mode.txt"
  diff -u <(printf '3\n5\n99\n') <(tr -d '\r' < "source-$mode.txt" | sed '/^$/d')
done
