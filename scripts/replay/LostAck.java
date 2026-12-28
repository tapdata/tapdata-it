package io.tapdata.it.replay;
import java.sql.*;
import java.lang.reflect.*;
import java.util.concurrent.atomic.AtomicInteger;

public class LostAck {
    public static void main(String[] args) throws Exception {
        String url="jdbc:postgresql://127.0.0.1:"+Integer.parseInt(args[0])+"/postgres?socketTimeout=10&connectTimeout=5";
        Replay.Factory db=()->DriverManager.getConnection(url,"postgres",System.getenv("PGPASSWORD"));
        AtomicInteger connections=new AtomicInteger();
        boolean[] seen={false};
        Replay.Factory wrapped=()->{
            Connection c=db.open();
            if(connections.incrementAndGet()!=2) return c;
            String[] table={null};
            return (Connection)Proxy.newProxyInstance(LostAck.class.getClassLoader(),new Class<?>[]{Connection.class},(proxy,m,a)->{
                if(m.getName().equals("prepareStatement")) table[0]=((String)a[0]).split(" ")[2];
                Object value;
                try { value=m.invoke(c,a); } catch(InvocationTargetException e) {throw e.getCause();}
                if(m.getName().equals("commit")){
                    if(!table[0].matches("p3x[0-9a-f]{32}")) throw new AssertionError();
                    try(Connection reader=db.open()){ Replay.read(reader,table[0],"[1=100]"); }
                    seen[0]=true;
                    throw new SQLTransientConnectionException("ack withheld","08007");
                }
                return value;
            });
        };
        try { Replay.one(wrapped,1,"G1"); throw new AssertionError("accepted unknown commit"); }
        catch(SQLTransientConnectionException e){
            if(!seen[0] || !"08007".equals(e.getSQLState())) throw e;
            System.out.println("G1 independent_read=[1=100] driver_result=08007");
        }
    }
}
