"""JY18. Eligible pool substitution from inception and component-specific delay."""
from .z8_jy_bridge_r3 import *
from .z8_jy_integration_roles import cash
from .z8_jy_proof import money
B17=loc('history-r1')
fullsteps=['trulyNoBNO','trulyNoLLY','exOilLag','coinLag','v7Lag','thirdLag','noRefund']
def setup18():
    p=read_json(P17/'protocol.json')
    p.update(strategy_id='Z8.JY18-pool',strategy_version='0.1.1',variants={k+'-'+s:'Z8.JY18-'+k+'-'+s+'@0.1.1'for s in fullsteps for k in names17},data_visibility=dict(parent=verified(P17),script=digest(Path(__file__))))
    p['parameters'].update(test='从开账同时在三版原195日评分剔除BNO或LLY，让其余标的共享同一竞争机制。另在无BNO时做单次平移。保留原资格日和观察时钟。另只平移加密目标、改用原SV12独立延迟路径并按历史同日重新结算V7贡献（基准保留原V7），仅诊断保护时钟，整仓目标滞后另见原生、只延后第三仓的原目标、或只取消候选被动释放并保留原主动回收。全程重新成交，旧仓未退不放行。同期锁定预留的现金对照用来解释第三仓交易价值，扣除V7调拨费。仅归因，禁止将移除某标的作为可直接采用的新规则。')
    return p
def rerun(c,k,mode):
    src=source() if k in candidates else inspect.getsource(play)
    if mode in ['trulyNoBNO','exOilLag','trulyNoLLY']:
        src=src.replace('    class Policy(j.first96.Rule):',"""    class Policy(j.first96.Rule):
        def __init__(self,*args):
            super().__init__(*args)
            z=self.base.ref.s
            a=z.score.copy();a[:,omit]=0.
            self.base.ref.s=SimpleNamespace(**(vars(z)|dict(score=a)))""")
    if mode=='v7Lag':src=src.replace("semi(c,'lag' if s=='lagV' else 'normal')","semi(c,'delay')")
    if mode=='coinLag':
        sl=':4' if mode=='coinLag'else '4:'
        token='    delta=abs(np.diff(w'
        insert=f'    w[1:,{sl}]=w[:-1,{sl}].copy()\n'
        src=src.replace(token,insert+token)
    if mode=='noRefund':
        src=src.replace("            return a\n    anchor=","            q['refund']=0.;q['returning']=0\n            return a\n    anchor=")
        assert "q['refund']=0." in src
    if mode=='thirdLag':
        src=src.replace('    def instrument(f):',"""    edits={'        if late:'+chr(10):'        if True:'+chr(10)}
    g=j.diag.clone(j.localguard.bind,edits)
    if third=='X109':
        # Same opening cap as JX109, applied to yesterday's wanted position.
        original=j.limits.diag.clone
        def patcher(ff,patches):return original(ff,dict(patches)|edits)
        g=d.locally(j.limits.patch.__wrapped__,diag=SimpleNamespace(clone=patcher))('entry',level,True,False)
    def instrument(f):""")
    omitted=0 if mode=='trulyNoLLY'else 3
    env=dict(globals(),omit=omitted);exec(compile(src,'<JY18 pool>','exec'),env)
    x=env['play'](c,candidates.get(k,k),s='single'if mode=='exOilLag'else 'normal')
    if mode in ['trulyNoBNO','exOilLag','trulyNoLLY']:assert not (x['asset']==j.names[omitted]).any()
    return x
def run():
    B17.mkdir(exist_ok=True);freeze(B17,setup18());print('sealed',flush=True)
    boot();log=[]
    for s in fullsteps[-2:]+fullsteps[:-2]:
        for c,k in product(cost,names17):
            if s=='noRefund'and k=='J01':continue
            x=rerun(c,k,s);f=f'{s}-{k}-{c}.npz'
            if s in ['trulyNoBNO','trulyNoLLY','noRefund']:
                z,r=cash(c,candidates.get(k,k),x)
                x.update(shadow=z)
            store(B17/f,**x);log.append(dict(key=k,cost=c,case=s,file=f))
            print(s,c,k,flush=True)
    rowsave(B17,'paths.csv',log);finish(B17,dict(n=len(log),forward=0,orders=False));print(verified(B17))
if __name__=='__main__':run()
