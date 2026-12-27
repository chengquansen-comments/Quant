"""WX46C. Robustness, event and cost attribution, with independent continuous walk-forward replay."""
from .z8_wx45_match import *
def specD():
    p=read_json(B46/'protocol.json')
    p.update(strategy_id='Z8.WX46C-audit',data_visibility=dict(source={f.name:verified(f)for f in [A45,B46,C46,L46]},script=digest(Path(__file__))))
    p['variants'].update(walk='Z8.WX46C-walk@1.0.0')
    p['parameters'].update(robust='对14条路径含基准，以双成本较低Calmar计算八、六块PBO，DSR含自相关。按两段各自首尾对齐非重叠126/252；年度与主事件块归因撤回只扣同步对数差，不重写交易。六邻域需两成本均保住末值并减少最差损失及15%次数，不允许最大回撤扩大。第504期起每126期按此前已结束双成本较低Calmar选择含J01方案，末40期保留，换版连续保留组合状态；J恢复全部原许可。对照全段固定版本。训练评分最后收益止于决策前一收盘。已见历史。',
      validation='以J01共同收益正负拆解对数差，列恢复、上涨与下跌超过10%等；日历净值单日另计。压力仅名义线性倍数，不模拟强平。追加反证为理想组合日亏损免赔8/10/12%，完美赔付前提下求使终值持平的每期保费率，扣除最大赔付日另算。保持原账不反馈，不是选项交易或可实现价格，不列候选。')
    return p
def rolling(route,c):
    s=inspect.getsource(replay45)
    n='        a=common*(total-reserve)/total'
    assert s.count(n)==1
    s=s.replace(n,"""        key=route[t];scale=cfg.get(key,1.);window=dict(short=21,long=126).get(key,63)
        first=dict(slower=.025,faster=.075).get(key,.05)
        if key=='J':lock[:]=0.;down[:]=0.;rebound[:]=0.
"""+n)
    env=dict(globals(),route=route);exec(compile(s,'<WX46 walk>','exec'),env)
    return env['replay45'](c,'walk')
def run():
    D46.mkdir(exist_ok=True);freeze(D46,specD());print('sealed',flush=True)
    for a in [C46,L46]:
        for q in data(a,'sources'):assert digest(path46(q['cost'],q['key']))==q['sha']
    ds=np.load(base22/'main.npz')['dates'].tolist()
    calendar=np.arange(np.datetime64(ds[0]),np.datetime64(ds[-1])+np.timedelta64(1,'D')).astype(str)
    ix=np.asarray(funds.core.days);assert calendar[ix].tolist()==ds
    audit=[];period=[];con=[];events=[];omit=[];floor=[];sims=[];blocks0=[];fold=[];wf=[];ret={};bt={};tails=[]
    for c in cost:
        a={k:read46(c,k)for k in keys45};bt[c]=a
        j=a['J'];r=np.diff(j['nav'])/j['nav'][:-1];pk=np.maximum.accumulate(j['nav'])
        ret[c]=np.column_stack([np.diff(a[k]['nav'])/a[k]['nav'][:-1]for k in keys45])
        for ph,l,h in spans:
            rr=r[l:h]
            for strike in [.08,.1,.12]:
                pay=(-strike-rr).clip(min=0)
                gain=np.log1p(rr+pay)-np.log1p(rr)
                def root(p):
                    lo=0.;hi=.1
                    for _ in range(55):
                        md=(lo+hi)/2
                        if np.log1p(rr+p-md).sum()>np.log1p(rr).sum():lo=md
                        else:hi=md
                    return lo if p.sum()>0 else 0.
                drop=pay.copy();drop[np.argmax(pay)]=0.
                floor.append(dict(cost=c,phase=ph,strike=strike,n=sum(pay>0),premium=root(pay),drop1=root(drop),gross=np.expm1(gain.sum()),top=gain.max()/gain.sum()if gain.sum()>0 else 0.))
        for idx,k in enumerate(keys45):
            x=a[k];v=x['nav'];u=np.diff(np.log(v/j['nav']));daily=np.diff(x['cal'])/x['cal'][:-1]
            g=funds.core.groups(x,j);s=rb.concentration(g)
            for name,value in g.items():blocks0.append(dict(cost=c,key=k,block=name,log=value))
            for year in sorted(set(q[:4]for q in ds[1:])):
                y=np.array([q[:4]==year for q in ds[1:]])
                omit.append(dict(cost=c,key=k,year=year,relative=np.expm1(u[y].sum()),exYear=np.expm1(u[~y].sum())))
            for ph,l,h in spans:
                tag=dict(key=k,cost=c,phase=ph);w={}
                for n,t in product([126,252],[False,True]):
                    z=rb.windows(ds[l:h+1],v[l:h+1],j['nav'][l:h+1],n,t)
                    w[str(n)+('T'if t else 'H')]=z['wins']/z['count']
                    for q in z['rows']:period.append(dict(**tag,width=n,tail=int(t),**q))
                if ph=='all':
                    ordered=sorted([max(0,x0)for x0 in g.values()],reverse=True)
                    audit.append(dict(**tag,**w,**s,**rb.dsr(ret[c],idx,len(keys45)),ex1=np.expm1(sum(g.values())-sum(ordered[:1])),ex3=np.expm1(sum(g.values())-sum(ordered[:3])),exWorstDay=np.expm1(u.sum()-u[np.argmin(r)])))
                q=ret[c][l:h,idx];z=r[l:h];d0=daily[ix[l]:ix[h]];day=calendar[ix[l]+1+np.argmin(d0)]
                tr=x['trace45'][l:h]
                for scale in [.5,1,1.5,2]:
                    net=(tr[:,8]+tr[:,9]+tr[:,13])*scale
                    sims.append(dict(**tag,scale=scale,maxTarget=max(net),p95=np.quantile(net,.95),n15=sum(net>.15+1.e-9),maxPending=max(tr[:,23])*scale,old=sum(scale*tr[:,23]>.15+1.e-9)))
                for ref in (['J','flat','era']if k in centres else ['J']):
                    b=j if ref=='J'else dict(np.load((C46 if ref=='flat'else L46)/f'{c}-{k}.npz'))
                    val=np.diff(np.log(v[l:h+1]/b['nav'][l:h+1]))
                    leg=(contrib(x)[l:h]-contrib(b)[l:h]).sum(0)
                    np.testing.assert_allclose(leg.sum(),val.sum(),atol=1.e-9)
                    con.append(dict(**tag,ref=ref,relative=np.expm1(val.sum()),net=val.sum(),up=val[z>0].sum(),down=val[z<=0].sum(),bigUp=val[z>=.1].sum(),bigDown=val[z<=-.1].sum(),recovery=val[(z>0)&(j['nav'][l:h]<pk[l:h])].sum(),
                       crypto=leg[0],v7=leg[1],third=leg[2],wins10=sum(q>=.10),down10=sum(q<=-.10),calWorst=min(d0),calDay=day,calendar10=sum(d0<=-.10),best=max(q)))
                for t in np.flatnonzero((abs(z)>=.08)if ph!='all'else (abs(z)>=1.)):
                    i=l+t
                    events.append(dict(**tag,start=ds[i],end=ds[i+1],j=z[t],candidate=q[t],diff=q[t]-z[t],cutC=tr[t,6],cutV=tr[t,7],c=x['book'][i,1]/size,v=x['book'][i,2]/size,third=x['book'][i,3]/size))
        print(c,flush=True)
    pbo=[]
    for n in [6,8]:
        v=rb.audit.pbo(ret,n,keys45)
        pbo.append(dict(n=n,pbo=v['pbo'],count=len(v['splits']),equal=sum(t['rank_fraction']==.5 for t in v['splits'])))
        for row in v['splits']:tails.append(dict(n=n,**row))
    route=['J']*1300
    for t in range(504,1300,126):
        n=min(t+126,1300)
        scores=[min(funds.core.stats(bt[c][k],bt[c]['J'],0,t-1)['calmar']for c in cost)for k in keys45]
        win=keys45[int(np.argmax(scores))];route[t:n]=[win]*(n-t)
        for k,score in zip(keys45,scores):fold.append(dict(cut=ds[t],end=ds[n],trainEnd=ds[t-1],key=k,calmar=score,chosen=int(k==win)))
    d.boot(d.state())
    for c in cost:
        x=rolling(route,c);b=bt[c]['J']
        store(D46/f'{c}-walk.npz',**x);np.testing.assert_allclose(x['nav'][:505],b['nav'][:505],rtol=1.e-9)
        for ph,l,h in periods0:
            for k,v in [('walk',x)]+[(q,bt[c][q])for q in keys45]:
                wf.append(dict(cost=c,key=k,phase=ph,**funds.core.stats(v,b,l,h)))
    for name,tab in [('check',audit),('windows',period),('attribution',con),('extremes',events),('years',omit),('ceiling',floor),('stress',sims),('blocks',blocks0),('training',fold),('walk',wf),('pbo',pbo),('splits',tails)]:rowsave(D46,name+'.csv',tab)
    finish(D46,dict(forward=0,orders=False,qualified=[]));print(verified(D46))
if __name__=='__main__':run()
