"""JYP05 diagnosis. Reproduce the parent before modifying any capacity rule."""
from .z8_jyp_review import *
from . import z8_jyp_integrate as origin
beforep=outp
def dest(tag):return here('lock-'+tag)
sourcep=dest('source')
def source():
    p=read_json(rootp/'protocol.json')
    for f in (rootp,ap,checkp,beforep):assert verified(f)==read_json(cat(beforep)/'JYP01-04.binding.json')['seals'][f.name]
    openp(sourcep,'source',dict(archive=verified(rootp),focus='JYP02/JYP04原换仓阻塞压力，逐时点重演。比较决策前已持、V7旧新并集、外部审批前后、真实模拟加密持仓与申报，逐腿记账。'))
    boot();rows=[];idx=[]
    for k in ['JYP02','JYP04','JYP01']:
        a=[];b=[];c='stress';s='stuck'
        class Seen(Integration):
            def remember(self,i,carry,row,common,eq):
                super().remember(i,carry,row,common,eq)
                v,q=self.old[i]
                a.append(np.r_[self.pos,self.pending[:4],carry/eq,common*(1-row['reserve']),v,q])
            def limit(self,i,f0,held,add,eq):
                f=super().limit(i,f0,held,add,eq)
                v,q=self.old[i];z=guard.cleared(held,add,f,eq);z[4:]=v
                legs=[guard.stress(x,0.)for x in np.eye(7)*z]
                np.testing.assert_allclose(sum(legs)+q*coeff34,self.limits[-1][4],atol=1.e-10)
                b.append(np.r_[held*eq/size,add*eq/size,z,legs,q])
                return f
        x=d.locally(run34,Budget=Seen,prep34=hook)(c,k,s)
        a=np.array(a);b=np.array(b);base=loadp1(c,k,s)
        for field in ['book','limits','nav','policy']:np.testing.assert_allclose(x[field],base[field],atol=1.e-8,rtol=1.e-10)
        assert a.shape==(1300,29) and b.shape==(1300,29)
        for i in range(1300):
            if x['limits'][i,4]<.93 and not 1140<=i<=1145:continue
            vals=dict(key=k,session=d34[i],cash=x['limits'][i,5],stress=x['limits'][i,4],oldC=abs(b[i,:4]).sum(),addC=abs(b[i,7:11]).sum(),oldV=abs(a[i,4:7]).sum(),planV=abs(a[i,22:25]).sum(),prior3=a[i,-1])
            for j0,symbol in enumerate(['BTC','ETH','SOL','HYPE','SOXS','SOXL','SPY']):
                for label,u in [('held',a[i,j0]),('cutGoal',a[i,18+j0]),('charge',b[i,21+j0]),('covered',b[i,14+j0])]:vals[symbol+'_'+label]=u
            rows.append(vals)
        store(sourcep/f'{k}.npz',atClose=a,atOrder=b)
        print(k,a[1143],b[1143],flush=True)
    rowsave(sourcep,'explain.csv',rows);finish(sourcep,dict(orders=False,observations=0));print(verified(sourcep))
if __name__=='__main__':source()
