"""WX29-32 historical audit. Only compare confirmed historical artifacts."""
from .z8_wx29_bottom import *
from . import z8_wx29_run as first
original=check29
check29=out29('combined')
keys=[a for a in first.keys+extra if not a.startswith('fixed')]+[a for a in first.keys+extra if a.startswith('fixed')]
centers=first.centers+['B','U']
def combined_init():
    first.init()
    with np.load(bottom29/'signals.npz')as z:
        for c in w.cost:
            for k in extra:
                a=z[k];bank(c)[k]=dict(bank(c)['J'],lim=np.repeat(a[:,0,0,None],4,axis=1),v7=a[:,1,0])
from tools.market.jm8_v11 import write_frozen

from .z8_wx21_coverage_r2 import drawdowns
@lru_cache(None)
def path(c,k,s='normal'):
    return dict(np.load((bottom29 if k in extra else run29)/f'{c}-{s}-{k}.npz'))
def score(a,l=0,h=1300):
    return rb.engine.nav_stats(a['nav'][l:h+1],ds[l:h+1])['calmar']
def run():
    check29.mkdir(exist_ok=True)
    while not (bottom29/'results.json').exists():time.sleep(3)
    for attempt in range(30):
        try:parent=w.verified(bottom29);break
        except (AssertionError,KeyError):time.sleep(2)
    p=w.read_json(bottom29/'protocol.json');p['variants'].update(names);p['parameters']['keys']=keys;p['parameters']['center']=centers
    p.update(strategy_id='Z8.WX30-32B-combined',strategy_version='1.0.1',data_visibility=dict(first=w.verified(run29),audit=w.verified(out29('audit-r2')),parent=parent,script=w.digest(Path(__file__))))
    p['parameters'].update(controls='对追加B和U两项并将合计25个非固定篮子版本作追加检验，原首轮不替换。对追加两项各自恒定缩放J01加密和V7目标，迭代最多四次使样本平均分仓名义差小于总账户0.02个百分点。以相同原预留规则重放，仅作历史归因。额外整体收益比例匹配另列。对归因按三仓逐日收益占总净收益比例链接成可加对数贡献。对J01共同日峰谷及恢复期分解，日历回撤另列。按原13阶段最大一、三段交叉替换J01目标，从开账重放。扩窗以既有路径回放为对照，再按逐折切换计划连续重放。')
    w.freeze(check29,p);print('sealed',flush=True)
    signals=dict(np.load(run29/'signals.npz'));signals.update(dict(np.load(bottom29/'signals.npz')));family=keys[:-5]
    daily={c:np.stack([core.ret(path(c,k))for k in family],axis=1)for c in w.cost}
    pbo={n:rb.audit.pbo(daily,n,family)['pbo']for n in [6,8]}
    tables={k:[]for k in ['summary','metrics','stages','episodes','windows','segments','years','walk','omissions','matched','actions','gates','paths']}
    def add(table,**kw):tables[table].append(kw)
    def part(a):
        u=a['book'][:,1:4]/75000;r=u.sum(1);y=np.diff(np.log(a['nav']))
        np.testing.assert_allclose(r,np.expm1(y),atol=1.e-10)
        return u*np.divide(y,r,out=np.ones_like(y),where=abs(r)>1.e-12)[:,None]
    route=['J']*1301
    for t in range(631,1300,126):
        h=min(1300,t+126);k=max(centers,key=lambda k:min(score(path(c,k),0,t-1)for c in w.cost))
        route[t:h]=[k]*(h-t);add('walk',start=ds[t],end=ds[h],selected=k)
    stats={};wins={};probs={};omit={};matches={};walks={}
    for c in w.cost:
        b=path(c,'J');ep=[e for e in drawdowns(np.log(b['nav']),ds)if e['depth']>=.1]
        for i,t in enumerate(ds[:-1]):
            add('paths',cost=c,day=t,end=ds[i+1],**{k:path(c,k)['nav'][i+1]/75000 for k in keys})
        for k in keys:
            a=path(c,k);g=signals[k][:-1];u=part(a)-part(b);r=u.sum(1)
            for s in cases:
                if s!='normal'and (k not in centers or s.startswith('v')and k not in ['B','U','E','M','R']):continue
                x=path(c,k,s);ref=path(c,'J',s if not s.startswith('v')else 'normal')
                np.testing.assert_allclose(x['cal'][core.days],x['nav'])
                for ph,l,h in w.spans:
                    v=x['book'][l:h];m=core.stats(x,ref,l,h);stats[c,k,s,ph]=m
                    add('metrics',cost=c,key=k,case=s,phase=ph,**m,gross=v[:,8].mean()/75000,crypto=v[:,6].mean()/75000,v7=v[:,7].mean()/75000,reserve=v[:,4].mean()/75000,fee=v[:,14].sum(),fund=v[:,15].sum(),turn=v[:,10].sum()*365.25/(core.days[h]-core.days[l]),pressure=v[:,22].max(),above=sum(v[:,22]>.85))
            for ph,l,h in w.spans:
                v=u[l:h];z=g[l:h];sign=core.ret(b)[l:h]>0
                add('stages',cost=c,key=k,phase=ph,onC=z[:,0,1].sum(),onV=z[:,1,1].sum(),activeC=(z[:,0,0]<1).sum(),activeV=(z[:,1,0]<1).sum(),dual=(z[:,:,0]<1).all(1).sum(),lockC=z[:,0,2].sum(),lockV=z[:,1,2].sum(),crypto=v[:,0].sum(),v7=v[:,1].sum(),third=v[:,2].sum(),onUp=v[sign].sum(),onDown=v[~sign].sum())
            if k in centers:
                for i in np.flatnonzero((g[:,:,0]<1).any(1)):
                    add('actions',cost=c,key=k,day=ds[i],end=ds[i+1],crypto=g[i,0,0],v7=g[i,1,0],warnC=g[i,0,1],warnV=g[i,1,1],lockC=g[i,0,2],lockV=g[i,1,2],logDelta=r[i])
            for seg in ep:
                l,h=seg['peak'],seg['trough'];end=seg['recovery']or 1300
                add('episodes',cost=c,key=k,peak=ds[l],trough=ds[h],end=ds[end],depth=seg['depth'],dropped=r[l:h].sum(),back3=r[h:min(h+3,end)].sum(),back=r[h:end].sum(),crypto=u[l:h,0].sum(),semi=u[l:h,1].sum(),third=u[l:h,2].sum(),active=(g[l:h,:,0]<1).any(1).sum())
            if k not in family:continue
            ws={};wins[c,k]=ws
            for width in [126,252]:
                for tail in [False,True]:
                    h=rb.windows(ds,a['nav'],b['nav'],width,tail);ws[str(width)+'-'+('tail'if tail else 'head')]=h
                    for q in h['rows']:add('windows',cost=c,key=k,width=width,tail=tail,**q)
            prob=rb.dsr(daily[c],family.index(k),len(family));probs[c,k]=prob
            ev=core.groups(a,b);ref=rb.concentration(ev)
            for i,v in ev.items():add('segments',cost=c,key=k,start=ds[blocks[int(i)][0]],end=ds[blocks[int(i)][1]],delta=v)
            for yr in sorted(set(v[:4]for v in ds[1:])):
                add('years',cost=c,key=k,year=yr,delta=np.expm1(r[[v[:4]!=yr for v in ds[1:]]].sum()))
            m,rel,cal=core.matched(a,b)
            add('summary',cost=c,key=k,**{n:v['wins']/v['count']for n,v in ws.items()},pbo6=pbo[6],pbo8=pbo[8],dsr=prob['adjusted'],dsr100=rb.dsr(daily[c],family.index(k),100)['adjusted'],top1=ref['top1'],top3=ref['top3'],effective=ref['effective'],positive=ref['positive'],negative=ref['negative_sum'],totalMatch=rel,calmar=score(a),matchedCalmar=cal)
    print('audit',pbo,flush=True)
    combined_init()
    for c in w.cost:
        b=path(c,'J')
        a=replay(c,'J',route=route);w.store(check29/f'{c}-walk.npz',**a)
        walks[c]=score(a,631)>score(b,631)
        for key in ['J','walk','B','U']:
            v=a if key=='walk'else path(c,key)
            add('matched',cost=c,key=key,kind='walk',l=631,scaleC=None,scaleS=None,errC=None,errS=None,delta=(v['nav'][-1]/v['nav'][631])/(b['nav'][-1]/b['nav'][631])-1,calmar=score(v,631),ref=score(b,631))
        for k in ['B','U']:
            a=path(c,k);target=a['book'][:,6:8].mean(0);f=target/b['book'][:,6:8].mean(0)
            for it in range(4):
                f=f.clip(0,1);bank(c)['constant']=dict(bank(c)['J'],lim=np.full((1301,4),f[0]),v7=np.full(1301,f[1]))
                z=replay(c,'constant');achieved=z['book'][:,6:8].mean(0);error=(achieved-target)/75000
                if max(abs(error))<.0002 or it==3:break
                f=f*target/achieved
            matches[c,k]=score(a)>score(z) and max(abs(error))<.0002
            w.store(check29/f'{c}-match-{k}.npz',**z)
            add('matched',cost=c,key=k,kind='constant',l=0,scaleC=f[0],scaleS=f[1],errC=error[0],errS=error[1],delta=core.rel(a,z),calmar=score(a),ref=score(z))
            omit[c,k]={}
            cache={}
            for rank in w.cost:
                ev=core.groups(path(rank,k),path(rank,'J'));order=sorted(ev,key=ev.get,reverse=True)
                for n in (1,3):
                    selected=tuple(sorted(order[:n]));rt=[k]*1301
                    for ix in selected:
                        l,h=blocks[int(ix)];rt[l:h]=['J']*(h-l)
                    if selected not in cache:cache[selected]=replay(c,k,route=rt)
                    z=cache[selected];m=core.stats(z,b,0,1300)
                    if n==1:omit[c,k][order[0]]=score(z)>score(b)
                    add('omissions',cost=c,key=k,rank=rank,n=n,segments=','.join(selected),**m)
            print(c,k,flush=True)
    for k in ['B','U']:
        win=lambda key,case:all(stats[c,key,case,'all']['calmar']>stats[c,'J',case,'all']['calmar']for c in w.cost)
        result=rb.decide({c:wins[c,k]for c in w.cost},{c:probs[c,k]for c in w.cost},pbo[8],[win(k+suffix,'normal')for suffix in ['lo','hi']],all(matches[c,k]for c in w.cost),win(k,'delay'),win(k,'normal'),complete=True,
            independent_events={c:core.groups(path(c,k),path(c,'J'))for c in w.cost},omissions={c:omit[c,k]for c in w.cost},walk_forward=all(walks.values()),forward=None,original_limits=all(stats[c,k,'normal','all']['relative']>=0 and stats[c,k,'normal','all']['dd']<stats[c,'J','normal','all']['dd']for c in w.cost))
        add('gates',key=k,status=result['status'],**result['gates'])
    for name,r in tables.items():w.rowsave(check29,name+'.csv',r)
    w.finish(check29,dict(forward=0,pbo=pbo[8]));print(w.verified(check29))
if __name__=='__main__':run()
