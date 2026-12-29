import java.lang.instrument.*;
import java.security.ProtectionDomain;
import java.util.*;
import java.nio.file.*;
import jdk.internal.org.objectweb.asm.*;
public class Boundary {
 public static void premain(String args, Instrumentation inst){
  inst.addTransformer(new ClassFileTransformer(){
   public byte[] transform(ClassLoader l,String name,Class<?> cls,ProtectionDomain d,byte[] bytes){
    if(name==null||!name.endsWith("/HazelcastSourcePdkDataNode"))return null;
    ClassReader cr=new ClassReader(bytes);
    ClassWriter cw=new ClassWriter(cr,ClassWriter.COMPUTE_MAXS);
    cr.accept(new ClassVisitor(Opcodes.ASM8,cw){
     public MethodVisitor visitMethod(int acc,String n,String desc,String sig,String[] ex){
      MethodVisitor m=super.visitMethod(acc,n,desc,sig,ex);
      if(!n.equals("lambda$generateStreamReadConsumer$62"))return m;
      return new MethodVisitor(Opcodes.ASM8,m){
       void mark(String phase){
        mv.visitLdcInsn(phase);
        for(int i:new int[]{0,2,3})mv.visitVarInsn(Opcodes.ALOAD,i);
        mv.visitMethodInsn(Opcodes.INVOKESTATIC,"Boundary","record","(Ljava/lang/String;Ljava/lang/Object;Ljava/util/List;Ljava/lang/Object;)V",false);
       }
       public void visitCode(){super.visitCode();mark("IN");}
       public void visitInsn(int opcode){if(opcode==Opcodes.RETURN)mark("OUT");super.visitInsn(opcode);}
      };
     }
    },0);
    System.err.println("SDL7 observer installed");
    return cw.toByteArray();
   }
  });
 }
 static Object get(Object o,String field)throws Exception{
  for(Class<?> c=o.getClass();c!=null;c=c.getSuperclass()){
   try{var m=c.getDeclaredMethod(field);m.setAccessible(true);return m.invoke(o);}catch(NoSuchMethodException ignored){}
  }
  return "?";
 }
 public static void record(String phase,Object source,List<?> events,Object offset){
  try{
   Object node=get(source,"getNode");
   String name=""+get(node,"getName");
   StringBuilder rows=new StringBuilder();
   if(events!=null)for(Object e:events)rows.append(e.getClass().getSimpleName()).append(":").append(get(e,"getAfter")).append(";");
   String line=System.currentTimeMillis()+"\t"+name+"\t"+phase+"\t"+rows+"\t"+offset+"\n";
   synchronized(Boundary.class){Files.writeString(Path.of("/tmp/observed.tsv"),line,StandardOpenOption.CREATE,StandardOpenOption.APPEND);}
   if(name.equals("sdl7_h3sql")&&phase.equals("OUT")&&rows.toString().contains("id=6}")&&events.size()==1&&Files.exists(Path.of("/tmp/h3-arm"))){
    Files.writeString(Path.of("/tmp/h3-hit"),line);
    while(Files.exists(Path.of("/tmp/h3-arm")))Thread.sleep(100);
   }
  }catch(Exception e){System.err.println("SDL7 observer failure "+e.getClass());}
 }
}
