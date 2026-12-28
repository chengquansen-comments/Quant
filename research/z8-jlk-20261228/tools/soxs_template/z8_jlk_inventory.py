"""Descriptive inventory coverage before realized losses, not loss attribution."""
from .z8_jlk_audit import *
def diagnostic():
    out=folder5('inventory')
    lock(out,'inventory',{'JLS57-R':policy5()},dict(type='事后描述。以前一决策时已持有与审批后目标的同向重合名义估计已有仓位占比。按未来一期共同收盘损益排序的最差1%、5%与全部期分列，禁止作为前瞻信号。分母为目标而非成交。'),[auditdir,B5])
    summary=[];series=[]
    for c in cost:
        x=dict(np.load(B5/f'{c}.npz'));z=x['requests'];target=abs(z[:,14,:7]);held=np.minimum(target,z[:,9,:7])
        np.testing.assert_allclose(target,abs(x['goal']),atol=1e-9)
        for k,sl,pl in [('joint',slice(0,7),x['book'][:,0]),('crypto',slice(0,4),money(x)[:,0]),('V7',slice(4,7),money(x)[:,1])]:
            a=held[:,sl].sum(1);b=target[:,sl].sum(1)
            for i in range(len(a)):
                series.append(dict(cost=c,sleeve=k,day=d34[i],end=d34[i+1],pnl=pl[i],overlap=a[i]*size,target=b[i]*size))
            for ph,l,h in spans:
                order=l+np.argsort(pl[l:h])
                for pct in (1,5,100):
                    ix=order[:int(np.ceil((h-l)*pct/100))]
                    summary.append(dict(cost=c,sleeve=k,phase=ph,worstPercent=pct,n=len(ix),overlap=a[ix].sum()/b[ix].sum(),target=b[ix].sum()*size,held=a[ix].sum()*size))
    rowsave(out,'overlap.csv',summary);rowsave(out,'daily.csv',series)
    finish(out,dict(orders=False,forward=0));print(verified(out))
if __name__=='__main__':diagnostic()

