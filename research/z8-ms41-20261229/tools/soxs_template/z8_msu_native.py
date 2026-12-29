"""Complete MS48. Keep all successful full-panel ledgers and align the native carry index."""
from .z8_msu_fill_r1 import *
E2=H/'03-native'
def shifted(c,k,scene='normal',scale=None,route=None):
    if scene!='native':return late(c,k,scene,scale,route)
    # The outer third-sleeve policy uses 1300-panel indices. The local gate starts at zero.
    def panel(c,rule,**kwargs):
        assert len(kwargs['changes'])==94
        kwargs['changes']=[Rule()]*(1300-94)+kwargs['changes']
        return m.d.locally(base.late,engine=engine)(c,rule,**kwargs)
    proxyBase=NS(late=panel,engine=base.engine)
    return m.d.locally(late,base=proxyBase)(c,k,scene,scale,route)
def saved():
    files=[E/f'{s}-{c}-{k}.npz' for c in COST for s in scenes[:-1]for k in selected(s)]
    assert len(files)==54 and set(files)==set(E.glob('*.npz'))
    pr=read_json(E/'protocol.json')
    assert read_json(E/'failed_run.json')['protocol_sha256']==digest(E/'protocol.json')
    for name,sha in pr['data_visibility']['code'].items():assert digest(Path(__file__).with_name(name))==sha
    return {f.name:digest(f)for f in [*files,E/'failed_run.json',E/'protocol.json']}
def run():
    valid(P)
    lock(E2,'48-native-r2',[P],dict(snapshot=saved(),fix='前六场景54条完整路径按摘要继承。原生94期第三仓使用原1300日绝对下标，本地风险状态保持0到93。只修复下标。母版压力与净值逐字段复核。'),names)
    for c in COST:
        x,*_=shifted(c,'41','native')
        for n,v in raw('D',c,'native').items():np.testing.assert_array_equal(x[n],v)
        for k in targets():
            m.d.locally(proof,late=shifted,E=E2)(c,k,'native')
            print(c,k,flush=True)
    assert saved()==read_json(E2/'protocol.json')['parameters']['snapshot']
    done(E2,stored=54,native=6)
if __name__=='__main__':
    try:run()
    except Exception as e:fail(E2,e);raise
