"""Conservative cash reservation with the explicit V7 refusal removed only once."""
from .z8_jlr_separate import *
D5=outp('net')
netset={'JLR95':a54,'JLR96':stricts['JLR80'],'JLR97':stricts['JLR79'],'JLR98':stricts['JLR77'],'JLR99':stricts['JLR78'],'JLR100':thirdset['JLR43']}
def settled(c,p,s='normal',scale=None):
    state=[]
    class Net(emergency()):
        def apply(self,i,raw,share,r,common,fv):
            proxy=self.carry5.copy()
            if i and not self.native:
                self.carry5[4:]=self.net
            permitted=super().apply(i,raw,share,r,common,fv)
            self.net=raw[4:]-(self.rec[-1][10:13]-self.rec[-1][13:16])
            original=np.maximum(guard.stack(proxy[4:],self.prevgoal[4:]),guard.stack(self.pos[4:],self.prevgoal[4:]))
            state.append(np.r_[proxy[4:],guard.stress(np.r_[self.rec[-1][6:10],original],self.owed),self.net])
            return permitted
        def remember(self,i,carry,row,common,eq):
            shadow=carry.copy()
            if not self.native:shadow[4:]=self.carry5[4:]*eq
            return super().remember(i,shadow,row,common,eq)
    sk=choices|{'JYP06':choices['JYP06']|dict(line=p[6])}
    y=d.locally(route3,layer=d.locally(layer,choices=sk),emergency=lambda:Net)(c,p,s,scale)
    y['conservative']=np.array(state)
    if s!='native':
        np.testing.assert_allclose(y['decision'][1:,19:22],y['conservative'][:-1,4:7],atol=1e-9)
        assert np.all(abs(y['conservative'][:,4:])+1.e-9>=abs(y['goal'][:,4:]))
    return y
def run5():
    freeze0(D5,'net',netset,dict(note='看到89和90后追加，区分前置仓龄留存预留和没有发出的V7新增。全额预留照旧，逐腿仅扣明确被本次V7新增压力限制拒绝的申请名义，不提前信用任何卖单或被动减持。不改变原有仓龄额度的跨日预留。仍取真实标记持仓和调整后旧义务的较大者。原口径按全部申请同时另计。只作事后反证，不新增阈值。',counts={k:complexity(v)for k,v in netset.items()}),[K1,K2,D4])
    boot();idx=[]
    for k,v in netset.items():
        for c in cost:
            x=settled(c,v);file=f'{c}-{k}.npz';store(D5/file,**x);idx.append(dict(key=k,cost=c,file=file))
            print(k,c,round((x['nav'][-1]/size)**(365.25/1891)-1,5),round(max(1-x['cal']/np.maximum.accumulate(x['cal'])),6),sum(x['limits'][:,4]>=1),flush=True)
    rowsave(D5,'index.csv',idx);finish(D5,dict(orders=False));print(verified(D5))
if __name__=='__main__':run5()

