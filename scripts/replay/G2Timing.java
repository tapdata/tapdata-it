package io.tapdata.it.replay;

import java.lang.management.ManagementFactory;
import java.lang.management.ThreadInfo;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Proxy;
import java.sql.Connection;
import java.sql.SQLTimeoutException;
import java.util.concurrent.*;
import java.util.concurrent.locks.LockSupport;

/** Observe an actual wait in unmodified Replay.one, then release it from another thread. */
public final class G2Timing {
    private final Replay.Factory db;
    private final boolean signal;
    private final long origin = System.nanoTime();
    private final long timeoutMs;
    private int opened, commits;
    private Connection a;
    private String id;
    private long visible, waiting, released, commitCall, commitAck, cleanup;
    private Future<?> observer;

    private G2Timing(Replay.Factory db, boolean signal) {
        this.db = db;
        this.signal = signal;
        timeoutMs = signal ? 5000 : 250;
    }

    private long now() { return System.nanoTime() - origin; }

    private static void require(boolean ok, String message) {
        if (!ok) throw new AssertionError(message);
    }

    private Connection open() throws Exception {
        Connection c = db.open();
        if (++opened != 2) return c; // reader, A, B
        a = c;
        return (Connection) Proxy.newProxyInstance(G2Timing.class.getClassLoader(),
                new Class<?>[]{Connection.class}, (proxy, method, args) -> {
            boolean commit = method.getName().equals("commit");
            if (commit) {
                commitCall = now();
                require(++commits == 1 && cleanup == 0, "unexpected commit");
            }
            if (method.getName().equals("rollback") && method.getParameterCount() == 0) {
                require(cleanup == 0, "duplicate rollback");
                cleanup = now();
            }
            try {
                Object result = method.invoke(c, args);
                if (commit) commitAck = now();
                return result;
            } catch (InvocationTargetException e) {
                throw e.getCause();
            }
        });
    }

    private static boolean inReplayWait(ThreadInfo info) {
        if (info == null || info.getThreadState() != Thread.State.TIMED_WAITING) return false;
        StackTraceElement[] stack = info.getStackTrace();
        for (int i = 1; i < stack.length; i++) {
            if (stack[i].getClassName().equals(Replay.class.getName())
                    && stack[i].getMethodName().equals("one")
                    && stack[i-1].getClassName().equals(CountDownLatch.class.getName())
                    && stack[i-1].getMethodName().equals("await")) return true;
        }
        return false;
    }

    private void observe(Thread worker, Runnable release) {
        var threads = ManagementFactory.getThreadMXBean();
        while (now() - visible < TimeUnit.MILLISECONDS.toNanos(timeoutMs)
                && !Thread.currentThread().isInterrupted()) {
            if (inReplayWait(threads.getThreadInfo(worker.getId(), 64))) {
                waiting = now();
                if (signal) {
                    released = now(); // signal invocation, not its return
                    release.run();
                }
                return;
            }
            LockSupport.parkNanos(100_000); // throttle sampling, never use a delay as proof
        }
        throw new AssertionError("Replay.one latch wait not observed");
    }

    private void run(int round) throws Exception {
        ExecutorService executor = Executors.newSingleThreadExecutor();
        try {
            Replay.Barrier barrier = (run, scenario, release) -> {
                require(id == null && "G2_commit".equals(scenario), "unexpected callback");
                id = run;
                try (Connection r = db.open()) {
                    r.setTransactionIsolation(Connection.TRANSACTION_READ_COMMITTED);
                    boolean ms = r.getMetaData().getDatabaseProductName().contains("SQL Server");
                    Replay.read(r, "p3x"+id+(ms ? " where id=22" : ""), "[22=b]");
                }
                require(!a.getAutoCommit(), "A not in transaction");
                Replay.read(a, "p3x"+id, "[11=a, 22=b]");
                visible = now();
                Thread worker = Thread.currentThread();
                observer = executor.submit(() -> observe(worker, release));
            };
            try {
                Replay.one(this::open, round, "G2_commit", barrier, timeoutMs);
                require(signal, "accepted missing signal");
            } catch (SQLTimeoutException e) {
                if (signal || !"B visible, A awaiting release".equals(e.getMessage())
                        || e.getSuppressed().length != 0) throw e;
            }
            require(observer != null, "callback skipped");
            observer.get(1, TimeUnit.SECONDS);
            require(visible > 0 && waiting > visible && cleanup > waiting, "invalid wait order");
            if (signal) {
                require(commits == 1 && released > waiting && commitCall > released
                        && commitAck > commitCall && cleanup > commitAck, "invalid commit order");
            } else {
                require(commits == 0 && released == 0 && cleanup - visible >= timeoutMs * 1_000_000L,
                        "early completion without release");
            }
            System.out.printf("%s %d %s B22_A11+22_ns=%d await_ns=%d release_ns=%d commit_ns=%d ack_ns=%d rollback_ns=%d%n",
                    id, round, signal ? "SIGNALED" : "WITHHELD", visible, waiting, released,
                    commitCall, commitAck, cleanup);
        } finally {
            executor.shutdownNow();
        }
    }

    public static void main(String[] args) throws Exception {
        Runner.port = Integer.parseInt(args[0]);
        Replay.Factory db = new Runner().replayConnections();
        for (int round = 1; round <= 2; round++) {
            new G2Timing(db, true).run(round);
            new G2Timing(db, false).run(round);
        }
    }
}
