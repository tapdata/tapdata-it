package io.tapdata.it.replay;

import java.sql.*;
import java.util.*;
import java.util.concurrent.*;

public final class Replay {
    public interface Factory { Connection open() throws Exception; }

    static void sql(Connection c, String s) throws SQLException {
        try (Statement st = c.createStatement()) {
            st.setQueryTimeout(5);
            st.execute(s);
        }
    }

    static void put(Connection c, String table, int id, String value) throws SQLException {
        try (PreparedStatement st = c.prepareStatement("insert into "+table+" values (?,?)")) {
            st.setQueryTimeout(5);
            st.setInt(1,id);
            st.setString(2,value);
            if (st.executeUpdate()!=1) throw new AssertionError("insert");
        }
    }

    private interface Cleanup extends AutoCloseable {
        void close() throws SQLException;
    }

    static String read(Connection r, String table, String expected) throws SQLException {
        return read(r, table, expected, false);
    }

    static String read(Connection r, String table, String expected, boolean onlyB) throws SQLException {
        String predicate = onlyB ? " where id=22" : "";
        List<String> rows = new ArrayList<>();
        try (Statement st = r.createStatement()) {
            st.setQueryTimeout(5);
            try (ResultSet rs = st.executeQuery("select id,v from "+table+predicate+" order by id")) {
                while (rs.next()) {
                    int key = rs.getInt(1);
                    String value = rs.getString(2);
                    if (key == 32 && !rs.wasNull())
                        throw new AssertionError("G3 key 32 must contain SQL NULL");
                    rows.add(key+"="+value);
                }
            }
        }
        if (!rows.toString().equals(expected)) throw new AssertionError(rows+" vs "+expected);
        return rows.toString();
    }

    public static void run(Factory factory) throws Exception {
        for (int round=1; round<=2; round++)
            for (String test : Arrays.asList("G1","G2_commit","G2_rollback","G2_timeout","G3","G4"))
                one(factory,round,test);
    }

    public interface Barrier {
        // Called after B is independently visible. Signal only after external checks pass.
        void onVisible(String runId, String scenario, Runnable release) throws Exception;
    }

    static void one(Factory factory, int round, String test) throws Exception {
        one(factory, round, test, (id, scenario, release) -> release.run(), 250);
    }

    public static void one(Factory factory, int round, String test, Barrier barrier, long timeoutMs) throws Exception {
        if (!Arrays.asList("G1","G2_commit","G2_rollback","G2_timeout","G3","G4").contains(test)
                || timeoutMs < 250) throw new IllegalArgumentException("scenario or timeout");
        String id = UUID.randomUUID().toString().replace("-","");
        String x="p3x"+id, y="p3y"+id;
        StringJoiner events = new StringJoiner("|");
        String status="RECORDED";
        try (Connection r=factory.open(); Connection a=factory.open(); Connection b=factory.open()) {
            r.setAutoCommit(true);
            r.setTransactionIsolation(Connection.TRANSACTION_READ_COMMITTED);
            boolean ms=r.getMetaData().getDatabaseProductName().contains("SQL Server");
            String ddl=" (id int primary key, v "+(ms?"nvarchar":"varchar")+"(64) null)";
            a.setAutoCommit(false);
            b.setAutoCommit(false);
            sql(r,"create table "+x+ddl);
            try (Cleanup dropX = () -> sql(r,"drop table "+x)) {
                sql(r,"create table "+y+ddl);
                // Resources close in reverse order and suppress secondary failures.
                try (Cleanup dropY = () -> sql(r,"drop table "+y);
                     Cleanup rollbackB = b::rollback;
                     Cleanup rollbackA = a::rollback) {
                    switch(test) {
                    case "G1":
                        for (int v=100;v<=300;v+=100) {
                            if(v==100) put(a,x,1,"100");
                            else sql(a,"update "+x+" set v='"+v+"' where id=1");
                            a.commit();
                            events.add("A.commit"+read(r,x,"[1="+v+"]"));
                        }
                        break;
                    case "G3":
                        put(a,x,31,"before");
                        Savepoint s=a.setSavepoint("p3");
                        put(a,x,32,null);
                        events.add("A.insert"+read(a,x,"[31=before, 32=null]"));
                        a.rollback(s);
                        events.add("A.rollbackToSavepoint"+read(a,x,"[31=before]"));
                        a.commit();
                        events.add("A.commit"+read(r,x,"[31=before]"));
                        sql(a,"delete from "+x+" where id=31");
                        a.commit();
                        events.add("A.delete.commit"+read(r,x,"[]"));
                        break;
                    case "G4":
                        put(a,x,41,"a"); a.commit(); events.add("A.x41");
                        put(b,y,41,"b"); b.commit(); events.add("B.y41");
                        put(a,x,42,"c"); a.commit(); events.add("A.x42");
                        put(b,y,42,"d"); b.commit(); events.add("B.y42");
                        put(b,y,43,"e"); b.commit(); events.add("B.y43");
                        events.add(read(r,x,"[41=a, 42=c]"));
                        events.add(read(r,y,"[41=b, 42=d, 43=e]"));
                        break;
                    default:
                        put(a,x,11,"a");
                        put(b,x,22,"b"); b.commit();
                        // Under locking READ COMMITTED a full scan could wait on A.
                        events.add("B.commit"+read(r,x,"[22=b]",ms));
                        CountDownLatch release=new CountDownLatch(1);
                        if (!test.equals("G2_timeout")) barrier.onVisible(id,test,release::countDown);
                        long start=System.nanoTime();
                        boolean ok=release.await(timeoutMs,TimeUnit.MILLISECONDS);
                        long elapsed=TimeUnit.NANOSECONDS.toMillis(System.nanoTime()-start);
                        if (!ok) {
                            if (!test.equals("G2_timeout") || elapsed<timeoutMs) throw new SQLTimeoutException("B visible, A awaiting release");
                            status="BLOCKED";
                            events.add("A.wait.timeout.ms="+elapsed);
                        } else if (test.equals("G2_timeout")) throw new AssertionError("unexpected release");
                        if (ok && test.equals("G2_commit")) {
                            a.commit();
                            events.add("A.commit"+read(r,x,"[11=a, 22=b]"));
                        } else {
                            a.rollback();
                            events.add("A.rollback"+read(r,x,"[22=b]"));
                        }
                    }
                }
            }
        } catch (Exception | AssertionError ex) {
            boolean blocked = (ex instanceof SQLTimeoutException && "B visible, A awaiting release".equals(ex.getMessage()))
                    || (ex instanceof SQLException && "08007".equals(((SQLException) ex).getSQLState()));
            System.err.println(id+" "+test+(blocked ? " BLOCKED " : " FAILED ")+events+" "+ex.getClass().getSimpleName());
            throw ex;
        }
        System.out.println(id+" "+round+" "+test+" "+status+" "+events+" cleanup=closed");
    }

}
