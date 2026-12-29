import re,hashlib
from pathlib import Path
expected=[
'G1 RECORDED A.commit[1=100]|A.commit[1=200]|A.commit[1=300]',
'G2_commit RECORDED B.commit[22=b]|A.commit[11=a, 22=b]',
'G2_rollback RECORDED B.commit[22=b]|A.rollback[22=b]',
'G2_timeout BLOCKED B.commit[22=b]|A.wait.timeout.ms=*|A.rollback[22=b]',
'G3 RECORDED A.insert[31=before, 32=null]|A.rollbackToSavepoint[31=before]|A.commit[31=before]|A.delete.commit[]',
'G4 RECORDED A.x41|B.y41|A.x42|B.y42|B.y43|[41=a, 42=c]|[41=b, 42=d, 43=e]']
def verify(lines,ids):
    if len(lines)!=12: raise ValueError("count")
    observed=[]
    for i,line in enumerate(lines):
        uid,r,body=line.split(' ',2)
        if not re.fullmatch('[0-9a-f]{32}',uid) or uid in ids: raise ValueError("id")
        ids.add(uid)
        if r!=str(i//6+1): raise ValueError("round")
        if i%6==3:
            match=re.search(r'ms=(\d+)\|',body)
            if not match or int(match[1])<250: raise ValueError("wait")
            body=body[:match.start(1)]+'*'+body[match.end(1):]
        if body!=expected[i%6]+' cleanup=closed': raise ValueError("event "+str(i))
        observed.append(body[:-len(' cleanup=closed')])
    if observed[:6]!=observed[6:]: raise ValueError("round mismatch")
    return hashlib.sha256('\n'.join(observed[:6]).encode()).hexdigest()
if __name__=='__main__':
    ids=set()
    for f in ['fresh.txt']:
        lines=Path(f).read_text().splitlines()
        digest=verify(lines,ids)
        print(f,'10 recorded, 2 blocked, matched')
    if not re.fullmatch(r'[a-f0-9]{32} G1 BLOCKED  SQLTransientConnectionException\nG1 independent_read=\[1=100\] driver_result=08007\nremaining_tables=0\n',Path('ack.txt').read_text()): raise ValueError("ack")
    for old,new in [('A.insert[31=before, 32=null]|',''),('A.rollbackToSavepoint[31=before]|',''),('A.commit[1=200]|',''),('B.y43','B.y42'),('cleanup=closed','cleanup=failed'),('BLOCKED','RECORDED'),('A.rollback','A.commit'),('ms=','ms=0|')]:
        try: verify([line.replace(old,new) for line in lines],set())
        except ValueError: continue
        raise ValueError('mutation accepted '+old)
    print('ack BLOCKED, 8 mutations rejected, schedule sha256',digest)
    barrier=Path('barrier.txt').read_text().splitlines()
    if len(barrier) != 6:
        raise ValueError("barrier count")
    for i, scenario in enumerate(("G2_commit", "G2_rollback")):
        if (not re.fullmatch(r'[a-f0-9]{32} 1 '+re.escape(expected[i+1]+' cleanup=closed'), barrier[2*i])
                or barrier[2*i+1] != scenario+' missing release BLOCKED'
                or not re.fullmatch(r'[a-f0-9]{32} '+scenario+r' BLOCKED B.commit\[22=b\] SQLTimeoutException', barrier[4+i])):
            raise ValueError(scenario+" barrier")
    print("external release and withheld signal matched")
