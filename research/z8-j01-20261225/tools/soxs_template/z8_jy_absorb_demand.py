"""JY24B. Post-table challenge of fresh target demand and legacy gaps."""
from .z8_jy_absorb_learn import *
B24=jy('fresh')
def make(k):
    g=inspect.getsource(grantfn)
    g=g.replace('    def grant(i,late,par,r,cap,common,eq,carry):',"""    past=[None];ok=np.zeros(2,bool)
    def grant(i,late,par,r,cap,common,eq,carry,prev_core):""")
    g=g.replace('        if choice==\'cash\'',"""        before=common if past[0]is None else past[0]
        held=carry/prev_core
        positive=lambda t:np.maximum(0.,abs(common)-np.where(common*t>0,abs(t),0.))
        inc=np.minimum(positive(before),positive(held))
        fresh=np.array([sum(inc[:4]),sum(inc[4:])])>1.e-10
        past[0]=common.copy()
        if p<=1.e-10:ok[:]=False
        else:ok[:]=fresh | (ok if choice=='persist'else False)
        goal*=ok
        if choice=='cash'""")
    env=dict(globals());exec(compile(g,'<JY24B>','exec'),env)
    code=inspect.getsource(wrapper).replace('grant(i,late,par,reserve,cap,common,eq,carry)','grant(i,late,par,reserve,cap,common,eq,carry,prev_core)')
    exec(compile(code,'<JY24B wrapper>','exec'),env)
    return d.locally(replay23,wrapper=env['wrapper']),d.locally(short23,wrapper=env['wrapper'])
def run():
    start23(B24,'fresh',dict(source=verified(G),timing='看到JY24两侧分化后追加，单独冻结。原即时回流有额度时，JY16主成本前后两段加密新增覆盖131/61天、V7为195/53天。取当期各工具目标绝对名义较上次同向目标增加且实仓未满足的较小部分，按两核心分开。fresh只在该仓当日存在真实新增才给其原份额，persist首次确认后该仓持续到本轮可退额度归零，两者均遵守2.5/5点阶梯。以JY25同阶梯对照，正常、去布油、原生与延迟。原生延迟用已推迟的目标与当时库存求缺口。',versions=['Z8.JY24B-'+k+'-'+s+'@0.1.0'for k in parents for s in ['fresh','persist']]))
    nt.prepare_native();boot();rows=[]
    for s in ['fresh','persist']:
        longfn,shortfn=make(s)
        for mode,k,c in product(['native','singleNative','normal','trulyNoBNO','single'],parents,cost):
            if mode in ['native','singleNative']:x=shortfn(c,k,s,'native'if mode=='native'else 'single')
            else:x=longfn(c,k,s,mode)
            f=f'{mode}-{c}-{k}-{s}.npz';store(B24/f,**x);rows.append(dict(key=k,cost=c,mode=s,case=mode,file=f));print(f,flush=True)
    rowsave(B24,'paths.csv',rows);finish(B24,dict(paths=len(rows),orders=False,forward=0));print(verified(B24))
if __name__=='__main__':run()
