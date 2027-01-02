# Transaction schedule regression

Use JDK 17, Maven, Python 3 and PostgreSQL binaries (initdb, pg_ctl and psql on PATH) as a non-root user. Set M2_REPO for a custom local Maven repository. The check starts a temporary loopback database and removes it on exit.

```sh
mvn -B -pl tapdata-connector-it -am package -DskipTests
mvn dependency:get -Dartifact=org.junit.platform:junit-platform-launcher:1.9.2
mvn dependency:get -Dartifact=org.postgresql:postgresql:42.7.5
bash scripts/replay/check.sh
```

Implement TransactionReplayIT on a ConnectorIT fixture with three independent JDBC connections to the same isolated schema. Select tag p3. The fixture owns its lease. Replay creates and drops two unique tables per scenario. External G2 callbacks must return promptly and signal asynchronously if needed. The timeout bounds the wait after callback return.

Two rounds check successive values, concurrent commit and rollback, withheld release, savepoint rollback and delete, and interleaved tables. Expect ten recorded schedules and two deliberate blocks. The separate lost acknowledgement check expects a blocked outcome even when the reader sees the write. These checks cover source observations only.

## SQL Server

Use a dedicated disposable SQL Server database with no p3-prefixed tables.
Supply P3_SQLSERVER_URL (a jdbc:sqlserver:// URL selecting that database with
loginTimeout=8 and socketTimeout=15000), P3_USER and P3_PASSWORD through
the environment. Keep credentials out of the URL. Set MSSQL_JAR to the
absolute path of mssql-jdbc-12.6.3.jre11.jar. Run from scripts/replay
after the build above.

```sh
bash check.sh sqlserver
```

The caller owns lease acquisition and release. The script checks the table
inventory before and after the suite and prints server and driver versions.
Compare the schedule digest with the PostgreSQL run. Both suites validate
each observed event against the same ordered expectations before hashing.

Set P3_EVIDENCE_DIR to a new directory path to retain available event,
barrier and lost acknowledgement records, stage and exit status. Failed runs include filtered diagnostics when available. Capture the console summary
separately for the normalized digest and inventory checks.

## G2 commit timing

The separate `timing.txt` check adds two pairs of G2 commit attempts. Each
callback verifies B through another connection (only key 22 on SQL Server)
and both rows through A. A second thread must observe the replay thread in
`TIMED_WAITING` at `Replay.one → CountDownLatch.await` before invoking the
release callback. A missed sample fails the check. This probe targets the
JDK 17 platform-thread implementation of this latch, not a generic JDBC wait.

Each row records monotonic nanoseconds relative to that attempt only.
`B22_A11+22` marks the completed reads, `await` the sampled wait,
`release` the call to signal, `commit` and `ack` entry and successful return
of A's JDBC commit, and `rollback` entry to final cleanup. The withheld
control requires a barrier timeout, zero release/commit/ack, and at least
250 ms from the completed reads to cleanup. This interval includes callback
overhead. It is not the time spent inside await. Match results by run ID
and check the suite exit status. These are source observations only.
