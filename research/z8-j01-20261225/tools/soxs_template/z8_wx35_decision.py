"""WX35B. Historical selection experiment. A recommendation is a research priority, never a trade."""
from .z8_wx35_measure import *
from functools import lru_cache
import math
def protocolB():
    p=read_json(A/'protocol.json')
    p.update(strategy_id='Z8.WX35B-decision',data_visibility=dict(parent=verified(A),script=digest(Path(__file__))))
    p['parameters'].update(test='看过去双成本较差改善值的首位，下一段同一候选双成本均优于J01才计功能命中。除了维持J01的零改善，还要比较同期按过去终值选出的版本。可用覆盖、机会、放弃次数、最差代价和回撤单列。主检验从252期起每126期，向后跨982的验证段整段剔除。两侧对齐及分界各自算，不混作样本。单侧符号检验比较同段按功能挑选与按收益挑选的较差成本功能差，剔除平局。每期单票、固定成本同时过，不把50个近邻当作独立证据。浮点容差1e-10。',
       restriction='胜率至少60%指有推荐的可用窗口，且至少4个推荐和两段均有推荐，两段分别多数实现双成本改善。无实际委托，未拼接各策略净值为可交易收益。时段太短只能判断历史可用性，不能说明因果或保证未来。')
    return p
eps=1.e-10
def signprob(n,k):
    return sum(math.comb(n,j)for j in range(k,n+1))/2**n if n else 1.
def blocks(width,align):
    if align=='seam':return [(982,1300)]
    begin=252 if align=='head'else 1300-((1300-252)//width)*width
    return [(t,t+width)for t in range(begin,1301-width,width)if not t<982<t+width]
def holm(qs):
    last=0.
    for i,q in enumerate(sorted(qs,key=lambda q:q['p'])):
        last=max(last,min(1.,(len(qs)-i)*q['p']));q['adjusted']=last
def run():
    B.mkdir(exist_ok=True);freeze(B,protocolB());print('sealed',flush=True)
    Z,m,keys=get25();ds=Z['dates'];count=len(keys)
    @lru_cache(None)
    def panel(l,h,band):
        t=measures(Z,m,l,h,band)
        return {k:v.reshape(2,count)for k,v in t.items()}
    def adv(l,h,band):
        t=panel(l,h,band)
        return {k:v.min(0)for k,v in t.items()}|{'pressure':(t['peak'][:,:1]-t['peak']).min(0)}
    def pick(a):
        b=np.where(np.isfinite(a)&(a>eps),a,-np.inf)
        return int(np.argmax(b))if np.isfinite(b).any()else 0
    records=[];scores=[];gates=[];ranking=[];stages=[]
    for width,align in [(126,'head'),(126,'tail'),(252,'head'),(252,'tail'),(318,'seam')]:
        for band in [21,5,42]:
            for style in (['past','recent','both']if band==21 else ['past']):
                for l,h in blocks(width,align):
                    train=adv(l-252 if style=='recent'else 0,l,band)
                    if style=='both':
                        s=adv(l-252,l-126,band);t=adv(l-126,l,band)
                        train={k:np.minimum(np.minimum(v,s[k]),t[k]) for k,v in train.items()}
                    future=adv(l,h,band);dual=panel(l,h,band)
                    ret=pick(train['net'])
                    group=columns+['net','pressure']
                    good=np.stack([train[k]>=-eps for k in group]).all(0)&np.stack([train[k]>eps for k in columns]).any(0)
                    good[0]=False
                    safe=int(np.argmax(np.where(good,train['net'],-np.inf)))if good.any()else 0
                    exact=np.stack([future[k]>=-eps for k in group]).all(0)&np.stack([future[k]>eps for k in columns]).any(0)
                    tag=dict(width=width,align=align,band=band,style=style,start=ds[l],end=ds[h],phase='pre'if l<982 else 'post')
                    stages.append(dict(**tag,select=keys[safe],eligible=good.sum(),actual=exact.sum(),delivered=int(exact[safe]),ret=keys[ret],versus=np.expm1(future['net'][ret])))
                    for r in columns:
                        k=pick(train[r]);actual=future[r];defined=np.isfinite(actual);comp=actual[ret]
                        act=bool(k and defined[k])
                        hit=int(act and actual[k]>eps);better=actual[k]-comp
                        if (width==126 and align=='head'and band==21 and style=='past')or align=='seam'and style=='past'and band==21:
                            for i,key in enumerate(keys):
                                ranking.append(clean(dict(**tag,role=r,key=key,prior=train[r][i],result=actual[i],net=future['net'][i],chosen=int(k==i))))
                        records.append(clean(dict(**tag,role=r,chosen=keys[k],growth=keys[ret],prior=train[r][k],proposed=int(k!=0),valid=int(act),hit=hit,next=actual[k],
                            m=dual[r][0,k],s=dual[r][1,k],baseline=comp,alternative=better,available=int((actual[1:]>eps).any()),mean=actual[1:][defined[1:]].mean()if defined[1:].any()else None,
                            opportunity=np.max(actual[defined])if defined.any()else None,relative=np.expm1(future['net'][k]),growthWin=int(future['net'][k]>eps),
                            pressure=future['pressure'][k],safe=int(exact[k]),fire=future['fire'][k],wood=future['wood'][k],water=future['water'][k],metal=future['metal'][k],earth=future['earth'][k])))
                subgroup=[]
                for r in columns:
                    lines=[q for q in records if q['width']==width and q['align']==align and q['style']==style and q['band']==band and q['role']==r]
                    selected=[a for a in lines if a['valid']]
                    win=sum(a['hit']for a in selected);n=len(selected)
                    pairs=[a['alternative']for a in lines if a['alternative']is not None and abs(a['alternative'])>eps]
                    odds=sum(v>0 for v in pairs)
                    split={}
                    for ph in ['pre','post']:
                        a=[q for q in selected if q['phase']==ph];split[ph]=len(a);split[ph+'Win']=sum(q['hit']for q in a)
                    summary=dict(width=width,align=align,band=band,style=style,role=r,folds=len(lines),picks=sum(q['proposed']for q in lines),
                        n=n,hit=win,fraction=win/n if n else None,**split,netWin=sum(a['growthWin']for a in selected),safe=sum(a['safe']for a in selected),
                        minNet=min((a['relative']for a in selected),default=None),netMedian=float(np.median([a['relative']for a in selected]))if n else None,
                        available=sum(q['available']for q in lines),vsGrowth=odds,pairs=len(pairs),p=signprob(len(pairs),odds),
                        vsAvg=sum(q['next']>q['mean']+eps for q in selected if q['mean']is not None))
                    subgroup.append(summary)
                holm(subgroup);scores+=subgroup
    for r in columns:
        q=[a for a in scores if a['role']==r and a['width']==126 and a['style']=='past'and a['band']==21]
        supported=all(a['n']>=4 and a['pre']>0 and a['post']>0 for a in q)
        good=all((a['fraction']or 0)>=.60 and a['preWin']>a['pre']/2 and a['postWin']>a['post']/2 for a in q)
        beats=all(a['vsGrowth']>a['pairs']/2 and a['adjusted']<.05 for a in q)
        gates.append(dict(role=r,support=int(supported),reliable=int(good),superior=int(beats),guide=int(good and beats and supported)))
    for k,tab in [('choices',records),('scores',scores),('gates',gates),('audit',ranking),('joint',stages)]:rowsave(B,k+'.csv',tab)
    finish(B,dict(guides=sum(q['guide']for q in gates),forward=0));print(verified(B))
if __name__=='__main__':run()
