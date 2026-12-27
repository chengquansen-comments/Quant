"""JY11/12. Freeze a separate falsification of phase attribution."""
from .z8_jy_structure_test import *
F=dest('jy11-12-r1')
keys12=[f'JY{kind}-{p}-21'for kind in [11,12]for p in range(4)]+[f'JY{kind}-2-{w}'for kind in [11,12]for w in [5,42]]
def play(c,k,s='normal',base='J01'):
    mode,p,w=k.split('-');p=int(p)
    def gate(i,late,prior,cap):
        q=phases()['mix'+w];t=max(0,i-int(late))
        if q[t]!=p:return cap
        step=.025 if not t or q[t-1]!=p else .05
        return min(cap,max(0.,prior-(step if mode=='JY12'else 0.)))
    src=inspect.getsource(makeguard)
    mark="    env=dict(vars(jx.localguard"
    assert src.count(mark)==1
    src=src.replace(mark,"""    assert src.count('        cap=ramp')==1
    src=src.replace('        cap=ramp','        cap=ramp=gate(i,late,prior,ramp)')
    env=dict(dict(vars(jx.localguard""")
    src=src.replace("else'blocked')","else'blocked'),gate=gate)")
    env=dict(globals(),gate=gate);exec(compile(src,'<JY phase>','exec'),env)
    return d.locally(run6,makeguard=env['makeguard'])(c,'phase',s,base)
def run():
    F.mkdir(exist_ok=True);p=read_json(G/'protocol.json')
    p.update(strategy_id='Z8.JY11-12-phase',strategy_version='0.1.1',variants={k:'Z8.'+k+'@0.1.1'for k in keys12},data_visibility=dict(parent=verified(G),cash=verified(GC),script=digest(Path(__file__))))
    p['parameters'].update(challenge='事后发现双核21/63转弱期第三仓相对双核账归因前后均负。该期在主成本有预留31/10段。对照修复、扩张、转弱、收缩四状态分别重跑。JY11在该状态将第三仓新额度限制至上期留存现值，JY12进一步将额度减去首期2.5、连续5个百分点，原有卖单优先，未退继续占用，组合不做空。退出状态后沿原阶梯恢复。转弱另测5/21与42/126，JV04替代底座、延迟与第三仓阻塞。首尾连续，必须计算所有阶段外溢。现有样本只允许反证。')
    freeze(F,p);print('sealed',flush=True);init();records=[]
    for base,s in [('J01','normal'),('JV04','normal'),('J01','delay'),('J01','block3')]:
        for k,c in product(keys12 if (base,s)==('J01','normal')else ['JY11-2-21','JY12-2-21'],cost):
            x=play(c,k,s,base)
            f=f'{base}-{s}-{k}-{c}.npz';store(F/f,**x)
            records.append(dict(base=base,case=s,key=k,cost=c,file=f));print(f,flush=True)
    rowsave(F,'paths.csv',records);finish(F,dict(paths=len(records),orders=False,forward=0));print(verified(F))
if __name__=='__main__':run()
