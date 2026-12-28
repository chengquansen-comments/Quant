"""Post-diagnosis controls: combine exhaustion and weakness, retain the original deep attack."""
from .z8_jlk_check import *
W=folder5('merged');G5=folder5('follow')
def unify(k,r,weak,prev,age):
    above=r['above200'];bull=r['bull'];dd=r['dd'];deep=dd>=(.20 if bull else .40)
    if (prev=='TOP'and above)or r['top']:return 'TOP','SPY',.90
    if not above and dd<.15:return 'CASH',None,0.
    if not above and not deep:return 'DEFENSE','SMH',.90 if bull else .50
    if above and not bull and dd<.15:return 'NORMAL','SMH',.50
    if r['bubble']or(bull and weak):
        return ('FADE','SMH',.50)if above else ('FADE_CASH',None,0.)
    return ('DEEP'if not above and deep else 'ATTACK'if dd>=.15 else 'NORMAL'),'SOXL',.99
def extra5(rule='none',vote=False,degree=0.,se='merge',mask='CVT',age=True):
    return policy5(se=se,rule=rule,vote=vote,mask=mask,age=age)|dict(power=degree)
extraarms={
 'JLS59-Idle':extra5(degree=2.5,se='floor'),
 'JLS59-Base':extra5(),
 'JLS59-Merge':extra5(vote=True),
 'JLS59-Flow':extra5(vote=True,degree=2.5),
 'JLS59-Low':extra5(vote=True,degree=2.),
 'JLS59-High':extra5(vote=True,degree=3.),
 'JLS57-Merge':extra5('loss',mask='CV'),
 'JLS58-Merge':extra5('both',mask='CV'),
 'JLS60-Merge':extra5('both'),
 'JLS60-Simple':extra5('loss'),
 'JLS60-Idle':extra5('loss',degree=2.5),
 'JLS60-Age0':extra5('both',age=False)}
def complexity_all(a):
    if 'power'not in a:return complexity5(a)
    x=complexity5(a|dict(se='floor'));merge=int(a['se']=='merge')
    x['groups']-=merge;x['signals']+=int(a['power']>0)-merge
    x.update(inside=int(x['groups']<=18 and x['signals']<=30))
    g=list(map(int,x['layers'].split('|')));g[1]-=merge
    s=list(map(int,x['items'].split('|')));s[1]-=merge;s[2]+=int(a['power']>0)
    return x|dict(layers='|'.join(map(str,g)),items='|'.join(map(str,s)))
reason5=dict(method='看到JLS59-D后追加。200线下只保留原深跌，普通弱反弹不进攻。在此基础上把相对弱势及泡沫动作合并，同一弱势状态在200线上为一半SMH等效，线下现金，不再另判50线，原TOP优先。行业8/13。释放的一组分别用于恢复双核投票、保留仓龄时增加统一许可。另试前轮JLS33的2.5次方供给及两邻档，计一项。全部事后反证，不以高收益替代控制回撤。',models=extraarms,counts={k:complexity_all(v)for k,v in extraarms.items()})
def industry_extra():
    sv=semi5.sv
    lock(W,'merge',{'JLS59-SMH-merge':dict(mode='merge')},reason5,[D,*batches5])
    sv.boot37();semi5.schemes['merge']=semi5.bearspec['guarded']
    sv.rules['merge']=sv.design('middle',up=1.4,gross=.95,down=.5)|dict(mode='merge')
    vec=sv.bind(semi5.vector,direction=unify)
    fn=sv.bind(sv.runone,vector=vec)
    t=vec(lambda day:dict(mode='merge'))('SMH',sv.prev.compiled[0],lambda day:{})
    for c in cost:
        z=fn((c,'merge','normal',None))
        store(W/f'{c}-merge.npz',x=z['x'][-1301:],e=z['exp'][-1301:],phase=np.array([t[day][0]for day in d34[:-1]]))
    finish(W,dict(orders=False));print(verified(W))
@lru_cache(None)
def leg5(c,k):return d.locally(industry.__wrapped__,V=W)(c,k)if k=='merge'else sector5(c,k)
def extra_path(c,a,s='normal',scale=None):
    if not a['power']:return d.locally(run5,sector5=leg5)(c,a,s,scale)
    src=inspect.getsource(safe_prep)
    t='        target=keep+share*(goal-keep);last=sum(abs(target))'
    sub='        target=gate.extra5(i,old,keep+share*(goal-keep),profits,symbols,cl,cap);last=sum(abs(target))'
    src=only(src,"    env=dict(prep34.__globals__)", "    src=only(src,'    def native_bind():',"+repr(f'    edit[{t!r}]={sub!r}\n    def native_bind():')+")\n    env=dict(prep34.__globals__)")
    n=dict(globals());exec(compile(src,'<capacity>','exec'),n)
    n.update(sector5=leg5,prep5x=n['safe_prep']())
    body=only(inspect.getsource(run5),'        prior5=None;prior3=None',"""        prior5=None;prior3=None
        def fraction(self,i,room):return min(1.,max(0.,room)/.5)**a['power']""")
    exec(compile(body,'<merged>','exec'),n)
    return n['run5'](c,a,s,scale)
def play6():
    assert all(v['inside']for v in reason5['counts'].values())
    lock(G5,'follow',extraarms,reason5,[*batches5,W,D,lab4.auditdir])
    boot();ix=[]
    for k,v in extraarms.items():
        for c in cost:ix.append(saveone(G5,k,c,'normal',extra_path(c,v)))
    rowsave(G5,'index.csv',ix);finish(G5,dict(orders=False,forward=0));print(verified(G5))
if __name__=='__main__':
    for directory,fn in [(W,industry_extra),(G5,play6)]:
        try:fn()
        except Exception as e:record_failure(directory,e);raise

