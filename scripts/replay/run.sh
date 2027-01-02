#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
stage() { echo "$1" > stage; }
stage compile
work=$(mktemp -d)
finish() {
    local status=$?
    set +e
    if (( status != 0 )); then
        # Keep only generated replay records, never JDBC messages or connection details.
        for name in runner barrier-error timing-error status; do
            if [[ -f "$work/$name" ]]; then
                grep -Ex '[a-f0-9]{32} (G1|G2_commit|G2_rollback|G2_timeout|G3|G4) (FAILED|BLOCKED) [][a-zA-Z0-9.=|, _-]* [A-Za-z0-9_$]+' "$work/$name" >> diagnostics.txt
                sed -nE 's/^Exception in thread "main" ([a-zA-Z0-9_.$]+).*/\1/p' "$work/$name" >> diagnostics.txt
            fi
        done
        if [[ -f "$work/ack" ]]; then cat "$work/ack" >> ack.txt; fi
        if [[ -s diagnostics.txt ]]; then cat diagnostics.txt >&2; fi
    fi
    if [[ -f "$work/db/postmaster.pid" ]]; then
        if ! pg_ctl -D "$work/db" -w stop >/dev/null; then
            if (( status == 0 )); then stage cleanup; status=1; fi
            exit "$status"
        fi
    fi
    rm -rf "$work"
    exit "$status"
}
trap finish EXIT
javac -cp "$1" -d "$work" Runner.java G2Timing.java BarrierCheck.java LostAck.java
stage database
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
fi
stage replay
java -cp "$work:$1" io.tapdata.it.replay.Runner "$port" >fresh.txt 2>"$work/runner" || { status=$?; cat "$work/runner" >&2; exit "$status"; }
stage barrier
java -cp "$work:$1" io.tapdata.it.replay.BarrierCheck "$port" >barrier.txt 2> "$work/barrier-error"
grep -Ex "[a-f0-9]{32} G2_(commit|rollback) BLOCKED B.commit\[22=b\] SQLTimeoutException" "$work/barrier-error" >>barrier.txt
stage timing
java -cp "$work:$1" io.tapdata.it.replay.G2Timing "$port" >timing.txt 2>"$work/timing-error"
grep -Ex "[a-f0-9]{32} G2_commit BLOCKED B.commit\[22=b\] SQLTimeoutException" "$work/timing-error" >>timing.txt
stage lost-ack
java -cp "$work:$1" io.tapdata.it.replay.LostAck "$port" >"$work/ack" 2> "$work/status"
grep -Ex "[a-f0-9]{32} G1 BLOCKED  SQLTransientConnectionException" "$work/status" > ack.txt
cat "$work/ack" >> ack.txt
rm "$work/ack"
stage inventory
if [[ $port == 0 ]]; then
    java -cp "$work:$1" io.tapdata.it.replay.SqlInventory
else
    test "$(psql -h "$work" -p "$port" -U postgres -Atc "select count(*) from pg_tables where tablename like 'p3%'")" = 0
fi
echo "remaining_tables=0" >> ack.txt
stage verify
python3 verify.py
stage complete
