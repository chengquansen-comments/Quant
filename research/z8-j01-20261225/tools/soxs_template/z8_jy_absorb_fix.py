"""Replace invalid JY16D third-sleeve partial execution controls only."""
from .z8_jy_absorb_match import *
FIX=jy('execution-r1')
def run():
    start23(FIX,'corrected',dict(supersedes=verified(SX),diagnostic=verified(U),scope='首轮JY16D的限价工厂把第三仓半量和阻塞两情景走成了正常成交，造成不对称压力。仅替换这20条路径，同时加跑4个即时版本，对齐父级的净值、日历及账本才使用。其余场景及JY16无此错误。'))
    boot();rows=[]
    for case in ['half3','block3']:
        src=inspect.getsource(wrapper)
        assert src.count("('entry',level,late,False)")==1
        src=src.replace("('entry',level,late,False)","('entry',level,late,True)")
        env=dict(globals());exec(compile(src,'<JY23 corrected price test>','exec'),env)
        fn=d.locally(replay23,wrapper=env['wrapper'])
        for s,c in product(['all']+mainm[2:],cost):
            x=fn(c,'JY16D',s,case);check23(c,'JY16D',s,x,case)
            f=f'{case}-{c}-JY16D-{s}.npz';store(FIX/f,**x)
            rows.append(dict(case=case,cost=c,mode=s,key='JY16D',file=f))
            print(f,flush=True)
    rowsave(FIX,'index.csv',rows);finish(FIX,dict(orders=False,paths=len(rows),forward=0));print(verified(FIX))
if __name__=='__main__':run()
