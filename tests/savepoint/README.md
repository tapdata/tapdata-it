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
