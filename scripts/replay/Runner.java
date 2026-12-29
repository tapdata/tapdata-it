package io.tapdata.it.replay;
import java.sql.*;
import org.junit.platform.launcher.core.*;
import org.junit.platform.launcher.listeners.*;
import static org.junit.platform.engine.discovery.DiscoverySelectors.selectClass;
import static org.junit.platform.launcher.TagFilter.includeTags;
public class Runner implements TransactionReplayIT {
    static int port;
    public Replay.Factory replayConnections(){
        if (port == 0) {
            String url = System.getenv("P3_SQLSERVER_URL");
            if (url == null || !url.startsWith("jdbc:sqlserver://"))
                throw new IllegalArgumentException("Expected an isolated SQL Server JDBC URL");
            return () -> DriverManager.getConnection(url, System.getenv("P3_USER"), System.getenv("P3_PASSWORD"));
        }
        return () -> DriverManager.getConnection("jdbc:postgresql://127.0.0.1:"+port+"/postgres?socketTimeout=10&connectTimeout=5","postgres",System.getenv("PGPASSWORD"));
    }
    public static void main(String[] args) {
        port=Integer.parseInt(args[0]);
        var listener=new SummaryGeneratingListener();
        var request=LauncherDiscoveryRequestBuilder.request().selectors(selectClass(Runner.class)).filters(includeTags("p3")).build();
        LauncherFactory.create().execute(request,listener);
        var s=listener.getSummary();
        s.printFailuresTo(new java.io.PrintWriter(System.err,true));
        if(s.getTestsFoundCount()!=1 || s.getTestsSucceededCount()!=1 || s.getTotalFailureCount()!=0) throw new AssertionError("JUnit replay failed");
        System.err.println("JUnit p3 found=1 passed=1");
    }
}
