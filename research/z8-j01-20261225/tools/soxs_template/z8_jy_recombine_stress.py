"""JY28 controlled cross-scenario comparison."""
from .z8_jy_recombine_r3 import *
import sys
S2=loc28('disrupt')
keyset=['J01','JY16','JY16D','CW','S31','X138',*focus28]
def start(f,name,settings):
    f.mkdir(exist_ok=True);p=read_json(P/'protocol.json')
    p.update(strategy_id='Z8.JY28-'+name,strategy_version='0.1.0',data_visibility=dict(parent=digest(P/'protocol.json'),script=digest(Path(__file__))))
    p['parameters'].update(settings);freeze(f,p);print('sealed',f.name,flush=True)
def read28(c,k):return dict(np.load(P/f'{c}-{k}.npz'))
def override(c,k,case):
    # Hold the JX109 pressure reference fixed to the original JX138 experiment.
    x=build(c,k,'normal'if case=='exOil'else case,without=case=='exOil')
    if case=='exOil':assert 'BNO'not in x['assets']
    if k in ['JY16','JY16D']:
        if case=='exOil':f=R/'z8-jy17-history-r1_20261227'/f'trulyNoBNO-{k}-{c}.npz'
        else:f=(prev.Y if k=='JY16'else prev.YD)/f'{c}-{k}-{case}.npz'
        with np.load(f)as y:np.testing.assert_allclose(x['nav'],y['nav'],rtol=1.e-9)
    if k=='CW'and case in ['delay','half','stuck']:
        i=next(i for i,r in enumerate(data(cw.Z,'metrics'))if r['case']==case and r['key']=='neutral'and r['cost']==c)
        np.testing.assert_allclose(x['nav'],np.load(cw.Z/'paths.npz')['nav'][i],rtol=1.e-9)
    return x
def run():
    more='--second'in sys.argv
    folder=S2 if more else S
    cases=['exOil','half3']if more else ['delay','half','stuck']
    start(folder,'disrupt'if more else 'stress',dict(keys=keyset,stress=cases,memo='普通卖量减半、原历史复合延迟、旧仓换仓阻塞；从首日排除BNO重排与第三仓半量单独重放。138控制始终以原JX109当时授权为边界。所有比较均以相同情景对照。'))
    boot();rows=[]
    for s,k,c in product(cases,keyset,cost):
        x=override(c,k,s)
        f=f'{s}-{c}-{k}.npz'
        store(folder/f,**{n:v for n,v in x.items()if n in ('nav','cal','book','peak','core','goal','prior','third','trace','ages','assets','trigger')})
        rows.append(dict(cost=c,key=k,case=s,file=f))
        if c=='stress':print(k,s,flush=True)
    rowsave(folder,'index.csv',rows);finish(folder,dict(paths=len(rows),orders=False,forward=0));print(verified(folder))
if __name__=='__main__':run()
