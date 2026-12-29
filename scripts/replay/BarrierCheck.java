package io.tapdata.it.replay;
import java.sql.*;
public class BarrierCheck {
    public static void main(String[] args) throws Exception {
        Runner.port=Integer.parseInt(args[0]);
        Replay.Factory db=new Runner().replayConnections();
        Replay.Barrier check=(id,scenario,release)->{
            try(Connection r=db.open()) {
                // Avoid scanning A's uncommitted row under locking READ COMMITTED.
                String predicate = r.getMetaData().getDatabaseProductName().contains("SQL Server")
                        ? " where id=22" : "";
                Replay.read(r,"p3x"+id+predicate,"[22=b]");
            }
            if(scenario.equals("G2_commit")) release.run();
        };
        Replay.one(db,1,"G2_commit",check,1000);
        try {
            Replay.one(db,1,"G2_rollback",check,250);
            throw new AssertionError("missing signal accepted");
        } catch(SQLTimeoutException expected) {
            if(!"B visible, A awaiting release".equals(expected.getMessage())) throw expected;
            System.out.println("missing release BLOCKED");
        }
    }
}
