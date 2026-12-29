package io.tapdata.it.replay;

import java.sql.*;

public class SqlInventory {
    public static void main(String[] args) throws Exception {
        Runner.port = 0;
        try (Connection c = new Runner().replayConnections().open();
             Statement st = c.createStatement()) {
            DatabaseMetaData meta = c.getMetaData();
            System.out.println(meta.getDatabaseProductName() + " " + meta.getDatabaseProductVersion()
                    + " JDBC " + meta.getDriverVersion());
            st.setQueryTimeout(5);
            try (ResultSet rs = st.executeQuery("select count(*) from sys.tables where name like 'p3%'")) {
                if (!rs.next() || rs.getInt(1) != 0)
                    throw new AssertionError("Expected an isolated database without replay tables");
                System.out.println("remaining_tables=0");
            }
        }
    }
}
