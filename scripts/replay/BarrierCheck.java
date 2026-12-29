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
        boolean[] called = {false}, released = {false};
        Replay.Factory guarded = () -> {
            Connection c = db.open();
            if (opened.incrementAndGet() != 2) return c; // reader, A, B
            return (Connection) Proxy.newProxyInstance(BarrierCheck.class.getClassLoader(),
                    new Class<?>[]{Connection.class}, (proxy, method, args) -> {
                if (method.getName().equals("commit") && !released[0])
                    throw new AssertionError("A committed before external release");
                try { return method.invoke(c, args); }
                catch (InvocationTargetException ex) { throw ex.getCause(); }
            });
        };
        Replay.Barrier check = (id, name, release) -> {
            if (!scenario.equals(name) || called[0]) throw new AssertionError("unexpected callback");
            try (Connection r = db.open()) {
                boolean ms = r.getMetaData().getDatabaseProductName().contains("SQL Server");
                Replay.read(r, "p3x"+id, "[22=b]", ms);
            }
            called[0] = true;
            if (signal) {
                released[0] = true;
                release.run();
            }
        };
        try {
            Replay.one(guarded, 1, scenario, check, 250);
            if (!signal) throw new AssertionError("missing signal accepted");
        } catch (SQLTimeoutException expected) {
            if (signal || !"B visible, A awaiting release".equals(expected.getMessage())
                    || expected.getSuppressed().length != 0) throw expected;
            System.out.println(scenario+" missing release BLOCKED");
        }
        if (!called[0]) throw new AssertionError("external reader skipped");
    }
}
