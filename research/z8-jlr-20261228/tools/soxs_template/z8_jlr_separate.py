"""JLR89–94: prior request reserved in full, only authorised positions go into stress."""
from .z8_jlr_check import *
D4=outp('separate')
pairs4={'JLR89':a54,'JLR90':stricts['JLR80'],'JLR91':stricts['JLR79'],'JLR92':stricts['JLR77'],'JLR93':stricts['JLR78'],'JLR94':thirdset['JLR43']}
def separate(c,p,s='normal',scale=None,mask=None,diagnostic=False):
    # The old request continues to cap room in the upstream allocation.
    # Both marked inventory and approved prior target enter the economic envelope.
    older=[]
    class Recorded(emergency()):
        def apply(self,i,raw,share,r,common,fv):
            self.saved=self.carry5.copy()
            self.authority=self.saved.copy()
            if self.prevgoal is not None and not self.native and (mask is None or mask[i]):
                self.authority[4:]=self.prevgoal[4:]
            self.carry5=self.authority
            out=super().apply(i,raw,share,r,common,fv)
            request=np.maximum(guard.stack(self.saved[4:],self.prevgoal[4:]),guard.stack(self.pos[4:],self.prevgoal[4:]))
            older.append(np.r_[self.saved[4:],guard.stress(np.r_[self.rec[-1][6:10],request],self.owed)])
            return out
        def remember(self,i,carry,r,common,eq):
            out=carry.copy()
            if not self.native:out[4:]=self.authority[4:]*eq
            return super().remember(i,out,r,common,eq)
    sk=choices|{'JYP06':choices['JYP06']|dict(line=p[6])}
    impl=d.locally(layer,choices=sk)
    fn=d.locally(route3,layer=impl,emergency=lambda:Recorded)
    x=fn(c,p,s,scale)
    x['conservative']=np.array(older)
    if s!='native'and mask is None:
        np.testing.assert_allclose(x['decision'][1:,19:22],x['goal'][:-1,4:],atol=1.e-8,rtol=1e-9)
    return x
def run4b():
    freeze0(D4,'separate',pairs4,dict(reason='前两条路径同时改变第三仓的资本预留和风险记账。分开观察。留足上游未剪请求对预算的占用，经济压力逐腿按审批前一目标与当前实仓取严，加上全部在途义务。未获批准部分持续占用预算但不直接作为已成交合约。另列原申请全额成仓上界。仅当真实未平义务可对账时才适用。起始日无独立实盘。',primary='JLR89',contrast='JLR90沿用已见的95%，非事前独立样本。91取85%；92与93调周期；94去第三仓放大。',counts={k:complexity(p)for k,p in pairs4.items()}),[K1,K2])
    boot();idx=[]
    for k,p in pairs4.items():
        for c in cost:
            a=separate(c,p);f=f'{c}-{k}.npz';store(D4/f,**a)
            idx.append(dict(key=k,cost=c,file=f))
            v=a['nav'];z=a['cal']
            print(k,c,round((v[-1]/size)**(365.25/1891)-1,4),round(max(1-z/np.maximum.accumulate(z)),6),sum(a['limits'][:,4]>=1),sum(a['conservative'][:,3]>=1),flush=True)
    rowsave(D4,'index.csv',idx);finish(D4,dict(orders=False));print(verified(D4))
if __name__=='__main__':run4b()

