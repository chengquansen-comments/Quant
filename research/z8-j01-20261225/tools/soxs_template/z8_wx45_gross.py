"""WX46E. Correct two era controls to match aggregate gross including third sleeve."""
from .z8_wx45_boost import *
Z46=dest('wx46-gross')
def run():
    Z46.mkdir(exist_ok=True);p=read_json(L46/'protocol.json')
    p.update(strategy_id='Z8.WX46E-gross',variants={k:'Z8.WX46E-'+k+'@1.0.0' for k in ['earth','pool']},data_visibility=dict(parent=verified(L46),parent2=verified(H46),failed=digest(E46/'failed_run.json'),script=digest(Path(__file__))))
    p['parameters'].update(recheck='首版分段匹配按两核心分别和合计核对，报告检查发现主成本earth前段和pool后段受第三仓影响，总名义偏差约0.104、0.118个百分点。重跑两条完整分段路径，不更改候选。固定加密系数，调整V7使两核心合计及三仓偏差近似对称，裁到每仓容限。仅看名义，最多4次，仍失败必须列证据不足。')
    freeze(Z46,p);print('sealed',flush=True);d.boot(d.state())
    m=data(L46,'metrics');rows=[];c='main';b=read46(c,'J')
    avg=lambda z:np.array([z['book'][l:h,6:9].mean(0)/size for _,l,h in spans[1:]])
    for k in ['earth','pool']:
        x=read46(c,k);y=dict(np.load(L46/f'{c}-{k}.npz'))
        frac=np.array([[float(r['cutC']),float(r['cutV'])]for r in data(L46,'tuning')if r['key']==k and r['cost']==c][-2:])
        for i in range(5):
            err=avg(y)-avg(x)
            ok=True
            for n,(ph,l,h)in enumerate(spans[1:]):
                u,v,t=err[n];pair=u+v
                rows.append(dict(key=k,phase=ph,iteration=i,cutC=frac[n,0],cutV=frac[n,1],errC=u,errV=v,errCore=pair,errGross=t))
                if max(abs(u),abs(v),abs(pair),abs(t))>.001:
                    ok=False;delta=np.clip((pair+t)/2,v-.00094,v+.00094)
                    frac[n,1]+=delta/avg(b)[n,1]
            if ok or i==4:break
            y=run46d(c,k,flat=frac)
        print(k,i,err,flush=True);assert ok
        store(Z46/f'{c}-{k}.npz',**y)
        for r,(_,l,h)in zip(metrics46(y,b,c,k,'era'),spans):
            old=next(q for q in m if q['key']==k and q['cost']==c and q['phase']==r['phase'])
            z=funds.core.stats(x,y,l,h)
            old.update(r,vsFlat=z['relative'],ddDiff=z['dd']-r['dd'],nDiff=z['n15']-r['n15'],captureRatio=z['capture'],valid=1)
    rowsave(Z46,'metrics.csv',m);rowsave(Z46,'checks.csv',rows)
    finish(Z46,dict(orders=False,forward=0));print(verified(Z46))
if __name__=='__main__':run()
