"""JY23-27 independent native execution. Same restrictions, seven contracts and third-sleeve liquidity."""
from .z8_jy_absorb import *
def start23(folder,tag,param):
    p=read_json(G/'protocol.json');folder.mkdir(exist_ok=True)
    p.update(strategy_id='Z8.JY23-'+tag,data_visibility=dict(protocol=digest(G/'protocol.json'),script=digest(Path(__file__))))
    p['parameters'].update(param);freeze(folder,p);print('sealed',tag,flush=True)
def short23(c,k,s,case):
    js,add,r=wrapper(c,s,start0)
    js=js.replace('g=entry23(level,late)','g=guard23')
    src=inspect.getsource(back17).replace('    js=source()if k in candidates else inspect.getsource(play)','    js=js23')
    src=src.replace('js=js,remove_idx=', 'js=js,guard23=guard23,remove_idx=')
    env=dict(globals(),js23=js,**add);exec(compile(src,'<JY23 native>','exec'),env)
    a,t,trig=env['back17'](c,k,case)
    x,_,_=stats17(a,t,c,k,'probe',trig)
    np.testing.assert_allclose(r[:,7],x['t'][:,0],atol=1e-8)
    if s in ['all','cash']:
        b=readshort(c,k,case)if s=='all'else named(D20,f'{case}-{k}-{c}-noRefund.npz')
        for f in ['nav','cal']:np.testing.assert_allclose(x[f],b[f],rtol=1.e-9)
    return dict(x,receipt=r)
def run():
    start23(N,'native',dict(short='原生94期独立初始仓，保留冻结的原195和过往63期J01影子状态。首日目标按手数预置核心，第三仓空仓，额度与确认过程重置。正常与单次平移均检查即时、现金与原档一致。'))
    nt.prepare_native();boot();idx=[]
    for s,case,k,c in product(modesAll,['native','single'],parents,cost):
        if s in near23 and case=='single':continue
        z=short23(c,k,s,case);f=f'{c}-{k}-{s}-{case}.npz'
        store(N/f,**z);idx.append(dict(cost=c,key=k,mode=s,case=case,file=f))
        if c=='stress':print(s,case,k,flush=True)
    rowsave(N,'index.csv',idx);finish(N,dict(orders=False,forward=0,paths=len(idx)));print(verified(N))
if __name__=='__main__':run()
