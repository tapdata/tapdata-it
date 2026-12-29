package io.tapdata.it.replay;

import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Proxy;
import java.sql.*;
import java.util.concurrent.atomic.AtomicInteger;

public class BarrierCheck {
    public static void main(String[] args) throws Exception {
        Runner.port = Integer.parseInt(args[0]);
        Replay.Factory db = new Runner().replayConnections();
        for (String scenario : new String[]{"G2_commit", "G2_rollback"}) {
            exercise(db, scenario, true);
            exercise(db, scenario, false);
        }
    }

    private static void exercise(Replay.Factory db, String scenario, boolean signal) throws Exception {
        AtomicInteger opened = new AtomicInteger();
        class State {
            Connection a;
            boolean called, released;
            long waitStart;
            int rollbacks, commits;
        }
        State state = new State();
        final long timeoutMs = 250;
        Replay.Factory guarded = () -> {
            Connection c = db.open();
            if (opened.incrementAndGet() != 2) return c; // reader, A, B
            state.a = c;
            return (Connection) Proxy.newProxyInstance(BarrierCheck.class.getClassLoader(),
                    new Class<?>[]{Connection.class}, (proxy, method, args) -> {
                if (method.getName().equals("commit")) {
                    if (!state.released) throw new AssertionError("A committed before external release");
                    state.commits++;
                }
                if (method.getName().equals("rollback") && method.getParameterCount() == 0) {
                    // Without a signal, only cleanup after the full timeout is allowed.
                    if (!state.released && (signal || !state.called ||
                            System.nanoTime() - state.waitStart < timeoutMs * 1_000_000L))
                        throw new AssertionError("A rolled back before external release or timeout");
                    state.rollbacks++;
                }
                try { return method.invoke(c, args); }
                catch (InvocationTargetException ex) { throw ex.getCause(); }
            });
        };
        Replay.Barrier check = (id, name, release) -> {
            if (!scenario.equals(name) || state.called) throw new AssertionError("unexpected callback");
            try (Connection r = db.open()) {
                boolean ms = r.getMetaData().getDatabaseProductName().contains("SQL Server");
                Replay.read(r, "p3x"+id, "[22=b]", ms);
            }
            // A must still see its uncommitted row alongside B's committed row.
            Replay.read(state.a, "p3x"+id, "[11=a, 22=b]");
            state.called = true;
            state.waitStart = System.nanoTime();
            if (signal) {
                state.released = true;
                release.run();
            }
        };
        try {
            Replay.one(guarded, 1, scenario, check, timeoutMs);
            if (!signal) throw new AssertionError("missing signal accepted");
        } catch (SQLTimeoutException expected) {
            if (signal || !"B visible, A awaiting release".equals(expected.getMessage())
                    || expected.getSuppressed().length != 0) throw expected;
            System.out.println(scenario+" missing release BLOCKED");
        }
        // Each run includes one final cleanup rollback.
        int businessRollback = signal && scenario.equals("G2_rollback") ? 1 : 0;
        int businessCommit = signal && scenario.equals("G2_commit") ? 1 : 0;
        if (state.rollbacks != businessRollback + 1 || state.commits != businessCommit)
            throw new AssertionError("unexpected transaction completion count");
        if (!state.called) throw new AssertionError("external reader skipped");
    }
}
