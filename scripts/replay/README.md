# Transaction schedule regression

Use JDK 17, Maven, Python 3 and PostgreSQL binaries (initdb, pg_ctl and psql on PATH) as a non-root user. Set M2_REPO for a custom local Maven repository. The check starts a temporary loopback database and removes it on exit.

```sh
mvn -B -pl tapdata-connector-it -am package -DskipTests
mvn dependency:get -Dartifact=org.junit.platform:junit-platform-launcher:1.8.1
mvn dependency:get -Dartifact=org.junit.jupiter:junit-jupiter-engine:5.8.1
mvn dependency:get -Dartifact=org.postgresql:postgresql:42.7.5
cd scripts/replay
bash check.sh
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

Set P3_EVIDENCE_DIR to a new directory path to retain the verified event,
barrier and lost acknowledgement records. Capture the console summary
separately for the normalized digest and inventory checks.
