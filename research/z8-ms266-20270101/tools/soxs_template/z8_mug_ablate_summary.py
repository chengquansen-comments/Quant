"""Summarize the completed 14b paths without imputing any unsaved turnover series."""
from .z8_mug_ablate_r1 import *
oldProbe=probe
probe=home/'14c-ablation'
def run():
    if sealed(probe):return
    cfg=read(oldProbe/'protocol.json')['parameters']['detail']
    assert cfg['off']==json.loads(json.dumps(jobs0()))
    files={f.name:digest(f)for f in oldProbe.glob('*.npz')}
    freeze(probe,[metricsC,fitC],dict(archive=files,source=digest(oldProbe/'protocol.json'),failure=digest(oldProbe/'failed_run.json'),scope='14b已重放所有对照路径，汇总接口缺少未导出的年换手序列。不补造换手，以实际净值、日历和三仓损益直接核算归因区间。'))
    try:
        rr=[];seen={}
        for tag in cfg['registration']:
            blocked=sorted(cfg['off'].get(tag,[]));sig=tag if not blocked else str(blocked)
            if sig not in seen:
                pool=[key for key in cfg['registration']if (key if key in roles else str(sorted(cfg['off'][key])))==sig and fp(oldProbe,'main',key).exists()]
                assert len(pool)==1,pool
                seen[sig]=pool[0]
            code=seen[sig]
            for c in costs:
                file=fp(oldProbe,c,code);assert digest(file)==files[file.name]
                x=load(file)
                if not fp(probe,c,code).exists():atomic_write(fp(probe,c,code),file.read_bytes())
                assert set(x['index'])==set(range(cut,N))
                np.testing.assert_allclose(x['cal'][days],x['nav'],rtol=1.e-10,atol=1.e-8)
                np.testing.assert_allclose(np.diff(x['nav'])/x['nav'][:-1],x['rows'][:,:3].sum(1),rtol=0.,atol=1.e-9)
                for ref in [G,B,roles.get(tag,'234A')]:
                    y=raw(c,ref)
                    for ph in ('actual','post','dual','late','native94'):
                        l,r=phases[ph];v=(x['rows'][l:r,:3]-y['rows'][l:r,:3]).sum(0)*S
                        def stat(q):
                            start=q['nav'][l:r+1];ann=(start[-1]/start[0])**(365.25/(days[r]-days[l]))-1.
                            return ann,ann/max(1.-start/np.maximum.accumulate(start))
                        ann,cm=stat(x);cal=x['cal'][days[l]:days[r]+1]
                        rr.append(dict(key=tag,ref=ref,phase=ph,cost=c,source=code,cr=v[0],industry=v[1],park=v[2],relative=x['nav'][r]/x['nav'][l]*y['nav'][l]/y['nav'][r]-1.,dd=max(1.-cal/np.maximum.accumulate(cal)),cagr=ann,calmar=cm,excessCM=cm-stat(y)[1]))
        csvout(probe,'effect',rr);end(probe,diagnostic=True,versions=cfg['registration'],paths=len(files))
    except Exception:fail(probe);raise
if __name__=='__main__':run()