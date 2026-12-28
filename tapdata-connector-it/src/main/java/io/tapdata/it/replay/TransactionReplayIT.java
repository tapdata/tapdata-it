package io.tapdata.it.replay;

import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

/** Opt in on a ConnectorIT subclass using fresh connections to its isolated database. */
public interface TransactionReplayIT {
    Replay.Factory replayConnections();

    @Test
    @Tag("p3")
    default void replayTransactions() throws Exception {
        Replay.run(replayConnections());
    }
}
