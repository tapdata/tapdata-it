# SDL7-H2-r1 · SC05.03 · SRC-SDL-001 v0.1

Run `bash tests/savepoint/run.sh` with Docker on x86-64 Linux. The ephemeral
SQL Server container uses synthetic data and is removed on exit. Mode 0 is
the control. Mode 1 rolls back only key 4. Both commit 3 and 5 together,
then 99 separately. CI checks live source SQL and replays sanitized historical
LogParser callback and target observations. It cannot qualify a new Engine build.

For live integration, provision two disposable databases with empty
dbo.T(id int PRIMARY KEY), separate empty PostgreSQL targets and unfiltered
LogParser tasks. After both reach CDC, run the control first, then repeat with
Savepoint=1 using `sqlcmd -b -d DATABASE -v Savepoint=0 -i workload.sql`.
After 120 seconds export each task's observed data using control.json as schema.
Use ordered source and target queries, all callback entry and return keys
(including repeats), the commit LSN for 99 and that task's persisted committed
LSN. Never substitute a callback for persistence. Run
`python3 check.py observation.json` per task. Archive inputs, transaction
trace, loaded versions and reports before removing only the disposable tasks
and databases. Missing observations block qualification. Delivery is at least
once. This case does not exercise subsequent DELETE or notification delivery.

## Disposable K3s lab

From a fresh working directory set SDL7_NAMESPACE (sdl7-nightly-*), SDL7_POD_UID
and LAB (absolute path to this lab directory). Use Python 3.10+ with assertions
enabled and kubectl. Pod lab7 must contain sql (sqlcmd), pg (psql), mongo
(mongosh, tapdata database) and app (JDK 17). Build Boundary.java with
`javac --add-exports java.base/jdk.internal.org.objectweb.asm=ALL-UNNAMED Boundary.java`
and package Boundary*.class with Premain-Class Boundary. Start only the isolated
Engine with the same export and -javaagent pointing at that JAR. Each database
below needs a separate empty source and target as above, FULL recovery, a
baseline backup, source node <database>sql and <database>-logparser in CDC.

* `python3 "$LAB/live.py"` uses sdl7_replay_control and sdl7_replay_savepoint.
  It writes live observations to evidence/ and polls for the persisted marker.
* `python3 "$LAB/h1.py"` uses sdl7_h1. B must leave the callback while A is open.
* `python3 "$LAB/round2.py"` uses sdl7_{r,c}{4,5,6}. Inspect raw callbacks
  separately for operation order, persistent offsets and delete images.
* Run h3.py last with sdl7_h3 and SDL7_RESTART set to the isolated supervisor
  executable. It receives stop or start, namespace and Pod UID, must verify ownership and
  /tmp/h3-hit, stop only the test Engine without flushing, remove /tmp/h3-arm,
  then on start relaunch with fresh /tmp/ie-2.log and preserve /tmp/observed.tsv.

Provisioning, supervisor and cleanup are lab responsibilities. Hosted CI only
checks recorded H1/H3 traces and the SQL/replay H2 case. A replay of 6 is
specific to this recording and is not required for live at-least-once delivery.
