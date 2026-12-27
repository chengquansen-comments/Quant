"""Execution stress, keeping historical double shift and single shift separate."""
from .z8_jy_integrate_r1 import *
def readp(c,k):return dict(np.load(F/f'{c}-{k}.npz'))
def stage(dir,name,info):
    dir.mkdir(exist_ok=True);p=read_json(F/'protocol.json')
    p.update(strategy_id='Z8.JY13-'+name,strategy_version='0.1.0',data_visibility=dict(protocol=digest(F/'protocol.json'),script=digest(Path(__file__))))
    p['parameters'].update(info);freeze(dir,p);print('sealed',name,flush=True)
def run():
    stage(T,'execution',dict(details='沿用JX95，delay保留旧复合延迟，single只平移一次核心目标与波动、第三仓指令和倍率；均不代表V7逐笔延后。另测SV12独立市场状态滞后。half即原引擎卖出半量，与sellHalf同义只算一次，另加thin容量减半。第三仓首次入场限价在半量及阻塞后执行。'))
    boot();idx=[]
    for s in ['delay','single','half','block3','half3','stuck','thin','lagV']:
        for c,k in product(cost,testkeys if s!='lagV'else ['V',*primary]):
            x=play(c,k,s)
            name=f'{s}-{c}-{k}.npz'
            store(T/name,**{f:x[f]for f in ['nav','cal','book','trace','peak','inv','trigger','actions']})
            idx.append(dict(cost=c,key=k,case=s,file=name))
            print(name,flush=True)
    rowsave(T,'index.csv',idx);finish(T,dict(paths=len(idx),forward=0,orders=False));print(verified(T))
if __name__=='__main__':run()
