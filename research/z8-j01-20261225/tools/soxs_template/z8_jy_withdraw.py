"""JY20 post-table withdrawal tests of idle reserve release and the entry ceiling."""
from .z8_jy_stability import *
D20=loc('withdraw')
withdraw=['none','noRefund','earlyOnly','entryOnly','noCatch','noCoord','phase0','phase1','phase2','phase3','noThird']
def pre():
    p=read_json(A17/'protocol.json')
    p.update(strategy_id='Z8.JY20-withdraw',strategy_version='0.1.0',variants={s+'-'+k+'-'+m:'Z8.JY20-'+s+'-'+k+'-'+m+'@0.1.0'for s,k,m in product(['native','single'],names17[1:],withdraw)},data_visibility=dict(parent=verified(A17),script=digest(Path(__file__))))
    p['parameters'].update(post='看到同窗差距与关闭被动归还的结果后追加的事后反证。固定原生成交，正常和单移。分离JY16D第三仓首挂上限与提前归还；不动JX57原主动回收，只撤额外被动退预留，全期或在双核21/63单一阶段撤回，当期不改变原195硬限制。按决策时阶段标记，连贯重做后续库存、成交与净损益。剔除全部第三仓调整时换回195，使用共同核心时钟。不选择新策略。')
    return p
def run20(c,k,s,m):
    js=source()
    if m=='entryOnly':js=js.replace("{'X109':j.flow}","{'X109':j.j93}")
    if m=='noCatch':js=js.replace("if coin and","if False and")
    if m=='noCoord':js=js.replace('if rule==2 else 0.', 'if False else 0.')
    if m.startswith('phase')or m=='noRefund':
        trigger='True'if m=='noRefund'else f"phase17[start0+i]=={m[-1]}"
        js=js.replace('            return a\n    anchor=',f"            if {trigger}:q['refund']=0.;q['returning']=0\n            return a\n    anchor=")
    src=inspect.getsource(back17)
    src=src.replace('    js=source()if k in candidates else inspect.getsource(play)','    js=policy17')
    src=src.replace('js=js,remove_idx=',"js=js,phase17=phase17,remove_idx=")
    src=src.replace('s=mode if mode in', 's=case17 if case17 in')
    if m=='earlyOnly':src=src.replace('    allowed=np.ones(94,bool)',"""    src=src.replace("limited=grid[k][0]=='X109'","limited=False")
    allowed=np.ones(94,bool)""")
    env=dict(globals(),policy17=js,case17=s,phase17=np.load(study/'clock.npz')['mix21'])
    exec(compile(src,'<JY20>','exec'),env)
    return env['back17'](c,k,'noThird'if m=='noThird'else 'native')
def run():
    D20.mkdir(exist_ok=True);freeze(D20,pre());print('sealed',flush=True)
    nt.prepare_native();boot();rows=[];summ=[];ix=np.arange(94)
    for s in ['native','single']:
        for c,k in product(cost,names17[1:]):
            b=readshort(c,'J01',s);x=readshort(c,k,s)
            for m in withdraw:
                if k=='JY16' and m in ['entryOnly','earlyOnly']:continue
                a,t,g=run20(c,k,s,m);z,_,_=stats17(a,t,c,k,s+'-'+m,g)
                if m=='none':np.testing.assert_allclose(z['nav'],x['nav'],rtol=1e-9)
                if s=='native'and m in ['noCatch','noCoord','noRefund','noThird']:np.testing.assert_allclose(z['nav'],readshort(c,k,m)['nav'],rtol=1e-9)
                file=f'{s}-{k}-{c}-{m}.npz';store(D20/file,**z)
                r=attr(x,z,ix);v=ret(x)-ret(z)
                rows.append(dict(case=s,cost=c,key=k,omit=m,file=file,vsJ=val(ret(z)-ret(b)),**r))
                if m=='noRefund':
                    for state in range(4):
                        ids=np.flatnonzero(np.load(study/'clock.npz')['mix21'][1206:1300]==state)
                        if len(ids):summ.append(dict(case=s,cost=c,key=k,stage=state,**attr(x,z,ids)))
            print(s,c,k,flush=True)
    rowsave(D20,'controls.csv',rows);rowsave(D20,'phases.csv',summ)
    finish(D20,dict(paths=len(rows),forward=0,orders=False));print(verified(D20))
if __name__=='__main__':run()
