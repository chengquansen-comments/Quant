"""WX41B. Falsify transferability by removing the concession on one asset, never the asset itself."""
from .z8_wx40_cards import *
L41=dest('wx41-assets')
assets=list(quote.coins[:4])
def spec():
    p=read_json(Y/'protocol.json')
    p.update(strategy_id='Z8.WX41B-assets',variants={f'Z8.WX41B-{label(k)}-leave-{a}@1.0.0':[k,a]for k,a in product([0,4],assets)},
      data_visibility=dict(source={u.name:verified(u)for u in [Y,U,A]},script=digest(Path(__file__))))
    p['parameters'].update(omit='见到前三日均以SOL为主后追加反证。逐一撤回每一币的D25，以原限价参与并保留完整资产池、跨日余量和本金路径。重放J与F底座双成本相对同底座，分前后。对照不按币择优，不产生特例。移除任何一币后两段或双成本转负，都不足以宣称跨资产通用净增。')
    return p
def run():
    L41.mkdir(exist_ok=True);freeze(L41,spec());print('sealed',flush=True)
    d.boot(d.state());out=[]
    source=inspect.getsource(active.replay)
    assert source.count('tick,25)if rotate')==1
    source=source.replace('tick,25)if rotate','tick,25)if rotate and j!=omit')
    for c,k in product(cost,[0,4]):
        ref=read(c,k);full=read(c,k+1)
        for j,asset in enumerate(assets):
            env=dict(vars(active),omit=j)
            exec(compile(source,'<WX41B>','exec'),env)
            x=env['replay'](c,k+1)
            if asset=='HYPE':np.testing.assert_allclose(x['nav'][:983],full['nav'][:983],atol=1.e-8)
            store(L41/f'{c}-{k}-{asset}.npz',**x)
            for ph,l,h in spans:
                z=funds.core.stats(x,ref,l,h);a=funds.core.stats(full,ref,l,h)
                out.append(dict(cost=c,base=label(k),omit=asset,phase=ph,original=a['relative'],diff=(1+z['relative'])/(1+a['relative'])-1,gross=x['book'][l:h,8].mean()/size,**z))
            print(c,k,asset,flush=True)
    rowsave(L41,'omission.csv',out);finish(L41,dict(forward=0,orders=False,paths=16));print(verified(L41))
if __name__=='__main__':run()
