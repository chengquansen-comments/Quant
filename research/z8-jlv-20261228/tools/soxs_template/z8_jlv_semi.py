"""One defensive permission across the direction account. Daily signals only."""
from .z8_jlv_source import *
sv=sector7.sv
configs=dict(
 spread='原顶部锁定不变。相对弱或过热同样转入SPY，首次不超过0.45、次日仍获许可0.90。长线下非顶部留现。',
 cool='保留顶部触发和原锁定条件，统一防守只在长线上留半仓SMH等效，线下现金。',
 cash='顶部与过热或弱势共用现金动作，保留顶部锁定时钟。',
 single='取消独立顶部锁定。顶部、相对弱或过热任一只在长线上留半仓SMH等效，线下现金。',
 pair='同single，同时要求高于50日线。',
 zero='同single，统一防守直接留现。',
 broad='同single，统一转入SPY，首0.45后0.90，长线下留现。',
 pause='保留顶部。等待、相对弱与过热合为一档，长线上需高于50线才持半仓SMH。',
 simple='同pause，长线上即可持半仓SMH。',
 later='同single，长线下只有原深跌可以进攻。',
 lock='顶部、相对弱、过热共用原顶部锁定时钟，长线上转半仓SMH，线下现金。')
def risk(k,r,weak,prior,age):
    if k not in configs:return sector7.advance(k,r,weak,prior,age)
    above=r['above200'];bull=r['bull'];deep=r['dd']>=(.20 if bull else .40)
    prev=None if r['flip']else prior
    age=0 if r['flip']else age
    top=r['top']or(prev=='T'and above and k in ('spread','cool','cash','pause','simple','lock'))
    def safe():
        if k in ('cash','zero')or not above or (k in ('pair','pause')and not r['above50']):
            return 'TOP',None,0.
        if k in ('spread','broad'):return 'TOP','SPY',.90 if prev in ('T','F') and age>=1 else .45
        return 'TOP','SMH',.5
    if top:
        if k in ('pause','simple'):return 'TOP','SPY',.90
        if k=='spread':return 'TOP','SPY',.90
        return safe()
    if not above and r['dd']<.15:return 'CASH',None,0.
    defense=.9 if bull else .5
    if not above and not deep and (not r['above20']or k=='later'):return 'DEFENSE','SMH',defense
    if above and not bull and r['dd']<.15:return 'NORMAL','SMH',.50
    fade=(bull and weak)or r['bubble']
    wait=not deep and age and (not r['rising20']or(not bull and age==1))
    if k in ('pause','simple'):
        if fade or wait:
            _,target,weight=safe()
            return 'FADE',target,weight
    else:
        if wait and not(bull and weak):
            return ('WAIT','SMH',defense) if prev=='D'else ('WAIT_CASH',None,0.)
        if fade:
            state,t,w=safe()
            if k in ('cool','cash','spread'):state='FADE'
            return state,t,w
    if not above and not deep:
        if prev not in ('N','L','A1'):return 'ADD1','SOXL',.33
        if prev=='A1':return 'ADD2','SOXL',.66
    return ('DEEP'if not above and deep else 'ATTACK'if r['dd']>=.15 else 'NORMAL'),'SOXL',.99
def engine8():
    sv.boot37()
    vsource.schemes.update(vsource.bearspec)
    sv.rules.update({k:sv.design('middle',up=1.4,gross=.95,down=.50)|dict(mode=k) for k in [*configs,'exact','unified50']})
    original=sv.bind(vsource.vector,direction=vsource.rule)
    def transition(k,r,weak,prior,age):
        return risk(k,r,weak,prior,age)
    src=inspect.getsource(sector7.compact_vector)
    # Preserve T only for original TOP. Keep F for a staged SPY re-entry.
    src=only(src,"elif state=='TOP':prior='T'","elif state=='TOP':prior='T'\n            elif state=='FADE' and target=='SPY':prior='F'")
    ns=dict(vars(sector7),methods=sector7.methods|configs,advance=transition)
    exec(compile(src,'<reduced direction>','exec'),ns)
    def vector(policy):
        def choose(sym,sigs,opts):
            old=original(policy)(sym,sigs,opts);new=ns['compact_vector'](policy)(sym,sigs,opts)
            return {t:(new[t]if policy(t)['mode']in ns['methods']else old[t])for t in old}
        return choose
    return sv.bind(sv.runone,vector=vector),ns['compact_vector']
def run():
    lock8(sm,'semi',{'JLC56-'+k:v for k,v in configs.items()}|{'JLC56-base':'精简母版复核'},
          dict(support='原顶部仅4段，保留原风险审批，新增SPY在同向许可延续时分两步。母版unified50，保留双短、原三本、深跌门槛和外层。新分支仅检验三类防守能否复用一个动作，不使用收益选择阈值。'),[support,V7,ZV,F])
    fn,vc=engine8();rows=[]
    signals=sv.prev.compiled[0];ref=vc(lambda t:dict(mode='unified50'))('SMH',signals,lambda t:{})
    for k in ['unified50',*configs]:
        dec=vc(lambda t:dict(mode=k))('SMH',signals,lambda t:{})
        flags=np.array([dec[t][1:]!=ref[t][1:]for t in d34[:-1]])
        for c in cost:
            v=fn((c,k,'normal',None));x=v['x'][-1301:];e=v['exp'][-1301:]
            with np.load(V7/f'{c}-unified50.npz')as z:
                if k=='unified50':
                    np.testing.assert_array_equal(x,z['x']);np.testing.assert_array_equal(e,z['e'])
                dx=np.max(abs(e-z['e']),axis=1)>1e-10
            store(sm/f'{c}-{k}.npz',x=x,e=e,phase=np.array([dec[t][0]for t in d34[:-1]]))
            rows.append(dict(key=k,cost=c,pre=flags[:982].sum(),post=flags[982:].sum(),n=dx.sum(),**count(flags)))
            print(c,k,int(flags.sum()),int(dx.sum()),flush=True)
    rowsave(sm,'index.csv',rows);finish(sm,dict(orders=False,forward=0));print(verified(sm))
if __name__=='__main__':
    try:run()
    except Exception as e:record_failure(sm,e);raise

