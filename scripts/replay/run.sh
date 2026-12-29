#!/bin/bash
set -euo pipefail
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
javac -cp "$1" -d "$work" Runner.java BarrierCheck.java LostAck.java
if [[ ${2:-postgres} == sqlserver ]]; then
    : "${P3_SQLSERVER_URL:?}" "${P3_USER:?}" "${P3_PASSWORD:?}"
    port=0
    javac -cp "$work:$1" -d "$work" SqlInventory.java
    java -cp "$work:$1" io.tapdata.it.replay.SqlInventory
else
    export PGPASSWORD=$(python3 -c 'import secrets;print(secrets.token_hex(24))')
    port=$(python3 -c 'import socket;s=socket.socket();s.bind(("127.0.0.1",0));print(s.getsockname()[1])')
    initdb -D "$work/db" --locale=C -U postgres --auth-host=scram-sha-256 --auth-local=trust --pwfile=<(echo "$PGPASSWORD") >/dev/null
    pg_ctl -D "$work/db" -w start -l "$work/log" -o "-k $work -h 127.0.0.1 -p $port" >/dev/null
    trap 'pg_ctl -D "$work/db" -w stop >/dev/null && rm -rf "$work"' EXIT
fi
java -cp "$work:$1" io.tapdata.it.replay.Runner "$port" >fresh.txt
java -cp "$work:$1" io.tapdata.it.replay.BarrierCheck "$port" >barrier.txt 2> "$work/barrier-error"
grep -Ex "[a-f0-9]{32} G2_rollback BLOCKED B.commit\[22=b\] SQLTimeoutException" "$work/barrier-error" >>barrier.txt
java -cp "$work:$1" io.tapdata.it.replay.LostAck "$port" >"$work/ack" 2> "$work/status"
grep -Ex "[a-f0-9]{32} G1 BLOCKED  SQLTransientConnectionException" "$work/status" > ack.txt
cat "$work/ack" >> ack.txt
if [[ $port == 0 ]]; then
    java -cp "$work:$1" io.tapdata.it.replay.SqlInventory
else
    test "$(psql -h "$work" -p "$port" -U postgres -Atc "select count(*) from pg_tables where tablename like 'p3%'")" = 0
fi
echo "remaining_tables=0" >> ack.txt
python3 verify.py
