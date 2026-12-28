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
