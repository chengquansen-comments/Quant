"""WX35D. Falsification of the proposed guidance standard with scale and alternative objectives."""
from .z8_wx35_intervene import *
Y=dest('challenge')
def protoD():
    p=read_json(B/'protocol.json')
    p.update(strategy_id='Z8.WX35D-challenge',data_visibility=dict(evidence=verified(B),source=verified(A),code=digest(Path(__file__))))
    p['parameters'].update(challenge='观察到双段确认的金和土看似较好后，只核对已选版本，不更换排序。按验证段平均总名义比例缩放J01日收益作为事后归因，另以前252期名义比例为事前对照。缩放为净收益近似，非新成交账本，不能取代晋级审计。金复核同一批J01极端日、最差10%和最大回撤，土复核21期盈利留存。水复核清仓，木火用5/21及42/126时钟复核。报告两种起点及分界。')
    return p
def run():
    Y.mkdir(exist_ok=True);freeze(Y,protoD());print('sealed',flush=True)
    Z,m,keys=get25();ds=Z['dates'].tolist();n=len(keys);out=[];summ=[]
    @lru_cache(None)
    def at(l,h,b):
        return measures(Z,m,l,h,b)
    for q in data(B,'choices'):
        if q['band']!='21'or q['style']not in ('both','past')or q['width']not in ('126','318')or q['chosen']==j1:continue
        l=ds.index(q['start']);h=ds.index(q['end']);role=q['role']
        tag=dict(align=q['align'],style=q['style'],role=role,start=q['start'],end=q['end'],phase=q['phase'],chosen=q['chosen'])
        v=at(l,h,21);fold=[]
        for cidx,c in enumerate(cost):
            j=cidx*n;i=j+keys.index(q['chosen']);ref=Z['nav'][j,l:h+1];a=Z['nav'][i,l:h+1]
            r=np.diff(ref)/ref[:-1];u=np.diff(a)/a[:-1];d=Z['D']
            cr=np.diff(np.log(Z['cal'][j,d[l]:d[h]+1]))
            share=v['gross'][i]/v['gross'][j]
            prior=at(l-252,l,21);oldShare=prior['gross'][i]/prior['gross'][j]
            def es(a,p=.05):return -np.sort(a)[:int(np.ceil(p*len(a)))].mean()
            def earth(a):
                nav=np.r_[1.,np.cumprod(1+a)];return np.sqrt(np.mean((1-nav/np.maximum.accumulate(nav))**2))
            def match(scale):
                if role=='metal':return es(r*scale)-es(u)
                if role=='earth':return earth(np.expm1(cr)*scale)-v['ulcer'][i]
                if role=='water':return np.nan
                mask=m['mix21'][l:h]==int(role=='fire')
                return (np.log1p(u)-np.log1p(scale*r))[mask].mean() if mask.any()else np.nan
            secondary=dict(metal=v['commonTail'][i],earth=v['keep'][i]-v['keep'][j],water=v['flat'][i],wood=at(l,h,5)['wood'][i],fire=at(l,h,5)['fire'][i])[role]
            tertiary=dict(metal=es(r,.1)-es(u,.1),earth=v['give'][j]-v['give'][i],water=v['old'][j]-v['old'][i],wood=at(l,h,42)['wood'][i],fire=at(l,h,42)['fire'][i])[role]
            fold.append(dict(goal=v[role][i],ret=np.expm1(v['net'][i]),secondary=secondary,other=tertiary,exAnte=match(oldShare),matched=match(share),maxdd=v['maxdd'][j]-v['maxdd'][i],peak=v['peak'][j]-v['peak'][i],scale=share))
        mini={k:min(r[k]for r in fold)if all(np.isfinite(r[k])for r in fold)else np.nan for k in fold[0]}
        out.append(clean(dict(**tag,**mini)))
    for align in ['head','tail','seam']:
        for style in ['past','both']:
            for role in columns:
                batch=[r for r in out if r['align']==align and r['style']==style and r['role']==role]
                success=lambda q,k:q[k]is not None and q[k]>eps
                summ.append(dict(align=align,style=style,role=role,n=len(batch),**{k:sum(success(r,k)for r in batch)if any(r[k]is not None for r in batch)else None for k in mini},
                   paired=sum(success(r,'goal')and success(r,'matched') for r in batch)if role!='water'else None,
                   netBoth=sum(success(r,'goal')and success(r,'ret')for r in batch),
                   strict=sum(all(success(r,k)for k in ['goal','secondary','other','ret'])and r['peak']>=-eps for r in batch)))
    rowsave(Y,'diagnostic.csv',out);rowsave(Y,'summary.csv',summ)
    finish(Y,dict(guidance='diagnostic only',forward=0));print(verified(Y))
if __name__=='__main__':run()
