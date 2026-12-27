"""Execution and same-reserve counterfactuals for the structural comparison."""
from .z8_jy_structure import *
GC=dest('jy06-cash')
def freeze6(folder,id,params):
    folder.mkdir(exist_ok=True)
    p=read_json(G/'protocol.json')
    p.update(strategy_id='Z8.JY06-'+id,data_visibility=dict(parent=digest(G/'protocol.json'),script=digest(Path(__file__))))
    p['parameters'].update(params)
    freeze(folder,p);print('sealed',flush=True)
def read6(c,k,base='J01'):return dict(np.load(G/f'{base}-{k}-{c}.npz'))
def stress6():
    freeze6(GS,'stress',dict(extra='全主线执行延迟，第三仓半量和卖出阻塞，双核加密半量和旧仓阻塞。纯双核无第三仓，第三仓冲击不重复。每情形独立连续重放。'))
    init();rows=[]
    for mode in ['delay','half3','block3','half','stuck']:
        for k,c in product(mainkeys,cost):
            if k=='JY06'and mode.endswith('3'):continue
            x=run6(c,k,mode);name=f'{mode}-{k}-{c}.npz'
            store(GS/name,**x);rows.append(dict(case=mode,key=k,cost=c,file=name))
            print(name,flush=True)
    rowsave(GS,'paths.csv',rows);finish(GS,dict(paths=len(rows),orders=False,forward=0));print(verified(GS))
def cash6():
    freeze6(GC,'cash',dict(extra='锁定各方案自己的每日预留、加密与V7实际倍率及调拨费。只将第三仓交易改为现金。固定规模下分别检查日收益和现金差，第三仓交易收益剥离V7调拨费。'))
    init();rows=[]
    for base,k,c in product(['J01','JV04'],mainkeys,cost):
        name=f'{base}-{k}-{c}.npz'
        while not (G/name).exists():time.sleep(2)
        x=read6(c,k,base)
        v,r=cash(c,base,x)
        np.testing.assert_allclose((x['book'][:,0]-r.sum(1)),x['book'][:,3]+x['book'][:,16],atol=1.e-6)
        store(GC/name,nav=v,raw=r)
        rows.append(dict(base=base,cost=c,key=k,file=name,parent=digest(G/name)))
        print(name,flush=True)
    rowsave(GC,'paths.csv',rows);finish(GC,dict(paths=len(rows),orders=False,forward=0));print(verified(GC))
if __name__=='__main__':
    import sys
    (cash6 if '--cash'in sys.argv else stress6)()
