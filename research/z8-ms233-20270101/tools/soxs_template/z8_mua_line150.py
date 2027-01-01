"""Temporary MS211-214 research review, preserving the original approvals and frozen results."""
from .z8_mua_fit import *
rev=home/'15-review150'
extra150=home/'16-peak150'
check150=home/'17-check150'
line=1.50
version='Z8.MS214-risk150@0.1.0'
scope='根据用户更新，150% 为研究压力峰值暂定上限，超过才判超限。100% 及以上仍列资金缺口预警。1.3 倍综合冲击和 1.5 倍固定规模冲击分开统计，均采用相同占用上限。对旧协议的敏感性分析，非事前独立试验，不改资金、基础倍率、80%/85%审批和正式版。其余指标与门槛保留。'
def score(rows,key,legacy=False):
    rr=pick(rows,key=key,phase='earlyClean');assert len(rr)==4
    hits=sum(v['exceed']for v in rr)
    field='heavyAlert'if legacy else 'heavyExceed'
    heavy=sum(max(0,v[field]-one(rows,phase='earlyClean',key=B,mode=v['mode'],cost=v['cost'])[field])for v in rr)
    stats=pick(table(matched,'fit'),key=key)
    return (-hits,min(int(v['match'])for v in stats),-heavy,*[min(float(q[g])for q in stats)for g in ('risk_cm','raw_cm','risk_sortino')])
def choose(rows,legacy=False):
    order=lambda k:score(rows,k,legacy)
    best=max(active,key=order);winner=best
    for candidate in ['214L','214S']:
        if order(candidate)[:3]!=order(best)[:3]:continue
        same=True
        for c in costs:
            x=one(table(matched,'fit'),key=candidate,cost=c);y=one(table(matched,'fit'),key=best,cost=c)
            for tag in ['raw_','risk_']:
                if float(x[tag+'cm'])<.995*float(y[tag+'cm'])or float(x[tag+'dd'])>float(y[tag+'dd'])+.001 or float(x[tag+'cagr'])<float(y[tag+'cagr'])-.005:same=False
        if same:winner=candidate;break
    return winner
def run():
    if sealed(rev):return
    assert sealed(metrics)and sealed(matched)
    freeze(rev,[metrics,matched,plan],dict(review=version,description=scope,warning=1.,cap=line,strict='大于',selection='仍只按813期原及配平两成本的综合超限数、匹配状态、重冲击相对正式的额外超限数、配平和原倍率较低Calmar及索提诺排序。精简保留规则不变。另保留重冲击100%预警排序作为敏感性对照。入篮段与其他门槛不变。'))
    try:
        rows=[]
        for k in keys:
            for c in costs:
                for mode in ('raw','risk'):
                    x=book(c,k,mode);m=book(c,k,mode,True);_,p,h=j.checks.stress(x,m)
                    for ph in ['earlyClean','actual','late','post','dual','native94']:
                        l,r=phases[ph];sl=slice(l-cut,r-cut)
                        u,v=p[sl],h[sl]
                        rows.append(dict(key=k,cost=c,mode=mode,phase=ph,peak=max(u),alert=int(sum(u>=1)),exceed=int(sum(u>line)),heavy=max(v),heavyAlert=int(sum(v>=1)),heavyExceed=int(sum(v>line))))
        winner=choose(rows);oldHeavy=choose(rows,True)
        rankRows=[dict(key=k,rank150=str(score(rows,k)),rankHeavyWarning=str(score(rows,k,True)))for k in keys]
        csvout(rev,'regular',rows);csvout(rev,'rank',rankRows)
        end(rev,review=version,winner=winner,original=selected(),keepHeavyWarning=oldHeavy,withFormal=max([B,*active],key=lambda k:score(rows,k)),line=line)
        print('review150',winner,oldHeavy,flush=True)
    except Exception:fail(rev);raise
def primary():return read(rev/'results.json')['results']['winner']
if __name__=='__main__':run()