"""Additional attribution, including BTC vs relative allocation of other coins."""
from mechanism import *
from explain import COLUMNS
def effects():
    ds=unpack(PANEL,'clock')['dates'];cut=ds.index(HYPE)
    rows={};exp=read_json(PATH/'explain.json')
    hist=unpack(PATH,'matrix-cumulative')
    matrix={};allkeys=read_json(PATH/'family.json')['cumulative']['keys']+MK
    for c in COST:
        q={j:unpack(SUP,c+'-'+j) for j in MK}
        matrix[c]=np.column_stack([hist[c],rates(np.column_stack([v['path']['nav'] for v in q.values()]))[126:]])
        targets=unpack(SUP,c+'-targets')['details']
        t=exp[c]['accounts']
        old={j:unpack(PATH,c+'-'+j) for j in ['E','I1','O0']}
        book=account(ds,c,q|dict(A0=old['O0']));book.pop('A0')
        for k,v in q.items():
            w=np.array(targets[k]['targets'])[:-1];p=np.array(v['log_parts'])
            book[k].update(log_parts=p.sum(0),pre_parts=p[:cut].sum(0),post_parts=p[cut:].sum(0),mean_target=w.mean(0),
              held=np.array(v['actual']).mean(0))
        table={};logs={j:np.array(v['log_parts']) for j,v in (old|q).items()}
        for prefix,end in [('V','I1'),('Q','QC')]:
            B,R=prefix+'B',prefix+'R'
            delta=logs[end]-logs['E']
            btc=(logs[B]-logs['E']+logs[end]-logs[R])/2
            other=delta-btc
            table[prefix]=dict(btc=btc.sum(0),other=other.sum(0),total=delta.sum(),btc_pre=btc[:cut].sum(),btc_post=btc[cut:].sum(),other_pre=other[:cut].sum(),other_post=other[cut:].sum())
        pieces={}
        for new,oldkey in [('E','A1'),('I7','A2'),('RP','A3'),('QALL','A4'),('FALL','A5')]:
            a=np.array(t['O0']['log_parts']);b=np.array((t|book)[new]['log_parts']);d0=np.array(t[oldkey]['log_parts'])
            pieces[oldkey]=dict(protected=new,allocation=b-a,remaining=d0-b,all=d0-a,share=(b-a).sum()/(d0-a).sum())
        rows[c]=dict(cases=book,split=table,bridge=pieces)
    pack(SUP,'matrix',matrix)
    pbo={str(j):audit.audit.pbo(matrix,j,allkeys) for j in [6,8]}
    dsr={j:{c:audit.dsr(m,allkeys.index(j),len(allkeys)) for c,m in matrix.items()} for j in NODES+MK}
    jm.write_frozen(SUP/'effects.json',clean(dict(keys=allkeys,columns=COLUMNS,pbo=pbo,dsr=dsr,rows=rows)))
    print(len(allkeys),[p['pbo'] for p in pbo.values()])
if __name__=='__main__':effects()

