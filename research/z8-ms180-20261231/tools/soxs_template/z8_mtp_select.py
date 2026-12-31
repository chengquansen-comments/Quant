"""MS176. Fitted objects receive only a training prefix. No validation or stress feedback into training."""
from .z8_mtp_core_r1 import *
from hashlib import sha256
from collections import defaultdict

def panel_at(end):
    data={}
    for k in [B,*keys]:
        for c in costs:
            for s in (beta if k!=B else beta[:1]):
                with np.load(path0(c,k,s))as f:
                    data[k,c,s]=(f['nav'][:end+1].copy(),f['stress13'][:end-cut].copy())
    return data
def digest_panel(d):
    return sha256(b''.join(v.tobytes()for key in sorted(d)for v in d[key])).hexdigest()
def maxdd(x):return float(max(1.-x/np.maximum.accumulate(x)))
def cm(x,l,r):
    p=x[l:r+1]
    assert len(p)==r-l+1 and maxdd(p)>0
    return float(((p[-1]/p[0])**(365.25/(days[r]-days[l]))-1.)/maxdd(p))
def generate(data,l,r):
    pairs={gen.label(i,j):(u,v)for i,u in enumerate(gen.short)for j,v in enumerate(gen.long)}
    family={k:[k]for k in pairs}
    for i in range(2):
        for j in range(2):family['173Q'+str(1+2*i+j)]=[gen.label(i+p,j+q)for p in [0,1]for q in [0,1]]
    family[gen.all9]=list(pairs)
    assert family==gen.members
    out={}
    for c in costs:
        def risk(k,s):
            v=data[k,c,s][0][l:r+1]
            return float(np.std(np.diff(v)/v[:-1],ddof=1))
        target=risk(B,1.075)
        for k in [B,*family]:
            options=beta[:1] if k==B else beta
            gaps=[(abs(risk(k,s)/target-1.),s) for s in options]
            gap,s=gaps[0] if gaps[0][0]<=.005 else min(gaps)
            out[k,c]=dict(scale=s,matched=int(gap<=.005),gap=gap,vol=risk(k,s),refVol=target,
                           tested=[(a,b)for b,a in gaps])
    return out
def learn(data,l,r,tag,tab):
    assert all(len(p)==r+1 and len(z0)==r-cut for p,z0 in data.values())
    tab['visibility'].append(dict(tag=tag,first=dates[l],last=dates[r],n=r-l,sha=digest_panel(data)))
    def evaluate(fit,k,i,j,mode='risk'):
        result=[];hits=0
        for c in costs:
            amp=fit[k,c]['scale'] if mode=='risk' else 1.075
            nav0,stress=data[k,c,amp]
            result.append(cm(nav0,i,j));hits+=int(sum(stress[max(0,i-cut):j-cut]>=1.))
        return min(result),hits,result
    res={k:[]for k in keys}
    fail={k:0 for k in keys}
    bad={k:0 for k in keys}
    def check(i,j,n):
        fitted=generate(data,i,j)
        for (k,c),v in fitted.items():
            tab['fit'].append(dict(tag=tag,fold=n,fitStart=dates[i],fitEnd=dates[j],key=k,cost=c,**v))
            if k!=B:bad[k]+=1-v['matched']
        return fitted
    for n,(a0,b0,i,j)in enumerate(gen.windows(l,r)):
        assert b0+21==i and j<=r
        inner=check(a0,b0,n)
        baseline=evaluate(inner,B,i,j)[0]
        for k in keys:
            score,h,bycost=evaluate(inner,k,i,j)
            hr=evaluate(inner,k,i,j,'raw')[1]
            res[k].append(score-baseline);fail[k]+=h+hr
            tab['inner'].append(dict(tag=tag,fold=n,key=k,trainStart=dates[a0],trainEnd=dates[b0],validStart=dates[i],validEnd=dates[j],c0=bycost[0],c1=bycost[1],low=score,ref=baseline,delta=score-baseline,hit=h,hitRaw=hr))
    outer=check(l,r,'refit')
    means={q:float(np.mean(v))for q,v in res.items()}
    worst={q:min(v)for q,v in res.items()}
    support0={}
    for k in keys:
        hit=evaluate(outer,k,l,r)[1]+evaluate(outer,k,l,r,'raw')[1]
        fail[k]+=hit
        group=gen.members[k]
        support0[k]=float(np.mean(sorted(means[q]for q in group)[:max(1,len(group)//2)]))
        tab['rank'].append(dict(tag=tag,key=k,invalid=bad[k],pressurePenalty=fail[k],lowStage=worst[k],mean=means[k],neighborhood=support0[k],score1=res[k][0],score2=res[k][1],score3=res[k][2],components=len(group)))
    def safety(k):return (-fail[k],-bad[k])
    point=max(gen.nodes,key=lambda x:(*safety(x),means[x],worst[x]))
    area=max(gen.blocks,key=lambda x:(*safety(x),support0[x],means[x]))
    candidates=[*gen.blocks,gen.all9]
    f=lambda x:(*safety(x),worst[x],means[x],len(gen.members[x]))
    floor=max(candidates,key=f)
    selected=dict(point=point,platform=area,ensemble=gen.all9,worst=floor)
    selected['nested']=max(selected.values(),key=f)
    selected['mother']=P
    for method,key in selected.items():
        tab['choices'].append(dict(tag=tag,method=method,key=key,mean=means[key],minimum=worst[key],neighbor=support0[key],penalty=fail[key],invalid=bad[key],main=outer[key,'main']['scale'],stress=outer[key,'stress']['scale'],gapMain=outer[key,'main']['gap'],gapStress=outer[key,'stress']['gap']))
    return selected,outer
def run():
    if check(lock):return
    assert check(grid) and check(plan)
    freeze(lock,'176-choose',[plan,grid],dict(training=train,schemes=models,gap=21,windows={n:gen.outer(n=='roll')for n in ['expand','roll']},frozen='内层优先原风险和配平1.3倍缺口罚次，加外层训练段缺口复核，按匹配失败数次序。嵌套在同一套内层验证块上选参数和方法，外层不参与。共振强度不用于再选择。'))
    try:
        tab=defaultdict(list)
        choices,_=learn(panel_at(train),0,train,'dev',tab)
        for scheme in ['expand','roll']:
            for n,(l,r,a0,b0)in enumerate(gen.outer(scheme=='roll')):
                assert r+21==a0
                name=scheme+str(n)
                q,fit=learn(panel_at(r),l,r,name,tab)
                for method,k in q.items():
                    for c in costs:
                        v=fit[k,c]
                        tab['schedule'].append(dict(tag=name,scheme=scheme,fold=n,method=method,cost=c,key=k,l=l,r=r,i=a0,j=b0,first=dates[l],lock=dates[r],start=dates[a0],end=dates[b0],n=b0-a0,scale=v['scale'],matched=v['matched'],gap=v['gap']))
        for tag,q in tab.items():save(lock,tag,q)
        end(lock,'各外层前缀单独截断，方法与参数均不使用外层计分。',selected=choices['nested'],methods=choices)
    except Exception as e:failed(lock,e);raise
if __name__=='__main__':run()
def elected():return read(lock/'results.json')['results']['methods']
def subject():return elected()['nested']
def fitted(c,k,tag='dev'):return only(table(lock,'fit'),cost=c,key=k,tag=tag,fold='refit')
def sizeP(c,k):return float(fitted(c,k)['scale'])
