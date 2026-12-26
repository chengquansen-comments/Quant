"""Retrospective time-block uncertainty in forecast error and calibration by market period."""
from .z8_wx11_speed_r2 import *
validation=R/'z8-wx11-calibration_20261226'
def run():
    validation.mkdir(exist_ok=True);p=read_json(estimate/'protocol.json')
    p.update(strategy_id='Z8.WX11-calibration',data_visibility=dict(forecasts=verified(estimate),script=digest(Path(__file__))))
    p['parameters'].update(diagnostic='事后分解。四模型分位损失与按日期等权校准，90/95/85分位，主压分开及时间窗分开。对模型差额以63与126共同日同步连续块复抽5000次，按含事件日数量重算均值，零样本跳过。不是独立前瞻。')
    freeze(validation,p);all0=data(estimate,'forecasts');rows=[]
    for c in cost:
        Z=np.load(estimate/(c+'.npz'))['q']
        for j,kind in enumerate(kinds):
            for ph,l,h in spans:
                r=[v for v in all0 if v['kind']==kind and v['cost']==c and l<=int(v['i'])<h]
                i=np.array([int(q['i'])for q in r]);a=np.array([coins.index(q['asset'])for q in r])
                true=np.array([float(q['loss'])for q in r])
                date_ids=i-l
                count=np.bincount(date_ids,minlength=h-l)
                has=(count>0).astype(float);rng=np.random.default_rng(110012)
                banks=[]
                for n in [63,126]:
                    start=rng.integers(0,h-l-n+1,(5000,int(np.ceil((h-l)/n))))
                    widths=np.full(start.shape[1],n);widths[-1]=h-l-n*(len(widths)-1)
                    def boot(x,start=start,widths=widths):
                        cs=np.r_[0.,x.cumsum()]
                        return (cs[start+widths]-cs[start]).sum(1)
                    banks.append((n,boot,boot(has)))
                for g,level in enumerate(levels):
                    z=Z[i,j,:,g,a]
                    assert np.isfinite(z).all()
                    if g==0:np.testing.assert_allclose(z,np.array([[float(t[n])for n in models]for t in r]))
                    def byday(x):return np.bincount(date_ids,weights=x,minlength=h-l)/np.maximum(1,count)
                    err=true[:,None]-z;loss=np.maximum(level*err,(level-1)*err)
                    for model,ref in [(1,0),(2,0),(3,0),(3,1),(3,2)]:
                        delta=byday(loss[:,ref]-loss[:,model])
                        rec=dict(cost=c,kind=kind,phase=ph,q=level,model=models[model],ref=models[ref],days=int(has.sum()),events=len(r),improvement=delta.sum()/has.sum(),
                            rel=delta.sum()/byday(loss[:,ref]).sum(),exceed=byday(true>z[:,model]).sum()/has.sum(),score=byday(loss[:,model]).sum()/has.sum())
                        for n,boot,d in banks:
                            vals=boot(delta)[d>0]/d[d>0]
                            rec.update({f'p05_{n}':np.quantile(vals,.05),f'p95_{n}':np.quantile(vals,.95),f'usable_{n}':len(vals)})
                        rows.append(rec)
    rowsave(validation,'models.csv',rows);finish(validation,dict(count=len(rows),forward=0));print(verified(validation))
if __name__=='__main__':run()
