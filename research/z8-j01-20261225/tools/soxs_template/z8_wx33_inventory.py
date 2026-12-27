"""Verify per-symbol floors before the original order filter; the aggregate can shrink in a rotation."""
from .z8_wx33_attribution import *
F=folder('wx34-inventory')
def run():
    F.mkdir(exist_ok=True)
    p=w.read_json(B/'protocol.json')
    p.update(strategy_id='Z8.WX34-inventory',data_visibility=dict(parent=w.verified(B),source=w.digest(Path(__file__)),code=w.digest(Path(budget.__file__))))
    p['parameters'].update(why='按币而非全仓复核只限新增。原定减仓继续执行，即便全仓名义下降，所换入的新币也可能受限。逐币验证原减仓不加码，并检查已归档的所有N/G家族和执行场景。')
    w.freeze(F,p);print('sealed',flush=True)
    class Witness(budget.Savings):
        def step(self,i,total,carry,reserve,common):
            target=common[:4].copy()*(total-reserve)
            held=carry[:4].copy()
            scale=super().step(i,total,carry,reserve,common)
            after=common[:4]*(total-reserve)
            out[i,0]=target;out[i,1]=held;out[i,2]=after
            return scale
    init();records=[]
    proof=d.locally(budget.replay,Savings=Witness)
    for c in w.cost:
        for file in sorted(B.glob(c+'-*.npz')):
            _,s,k=file.stem.split('-')
            if k=='J'or k.startswith('T'):continue
            out=np.zeros((1300,3,4));v=proof(c,k,s);b=load(file)
            for col in ['cal','nav','book','trace']:np.testing.assert_allclose(v[col],b[col],atol=1.e-9)
            x,h,y=out.transpose(1,0,2)
            assert np.min(h)>-1.e-6
            np.testing.assert_allclose(y,np.minimum(x,np.maximum(h,x*(1-v['trace'][:,0,1,None]))),atol=1.e-6)
            floor=np.minimum(x,h)
            assert (y>=floor-1.e-6).all()
            n=np.minimum(h.sum(1),x.sum(1))-y.sum(1)
            records.append(dict(cost=c,key=k,case=s,rotations=sum(n>1.e-6),maxDifference=n.max(),worst=(y-floor).min()))
            w.store(F/file.name,intent=x,prior=h,after=y)
        print(c,flush=True)
    w.rowsave(F,'coverage.csv',records);w.finish(F,dict(n=len(records),forward=0));print(w.verified(F))
if __name__=='__main__':run()
