"""Separate slower exits, slower additions and their interaction without credit for unfilled sales."""
from .z8_mto_risk_r1 import *
clockO=home/'00b-settlement'
lagO=home/'04b-lag'
modes=['normal','slow','entry','half3']
def bench(c,k,use,mode):
    if mode in ('slow','entry'):
        tag=k if use=='raw' or k==B else k+'-risk'
        return load(file(clockO,c,tag,mode))
    if k==B:return basic(c,k,mode)[0]
    return oldcase(c,mode,use)[0]
def marked(c,x,mode,k,use,p):
    b=bench(c,B,use,mode);m=bench(c,P,use,mode)
    for ph in ('full','pre','post','late'):
        i,j=segments[ph]
        def rel(q):return (x['nav'][j]/x['nav'][i])/(q['nav'][j]/q['nav'][i])-1
        r=metric(x,b,i,j)
        s=metric(m,b,i,j)
        l=max(0,i-cut);h=j-cut
        old=x['prior'][l:h];reserve=x['room'][l:h,4]
        area=(old>1.e-9)&(x['third'][l:h]+1.e-9<old)
        q=x['approval'][l:h,11:13]
        p.append(dict(cost=c,key=k,series=use,case=mode,phase=ph,vs168=rel(m),cm168=s['calmar'],dd168=s['dd'],nDue=sum(area),stuck=sum((old>1.e-9)&(x['third'][l:h]<1.e-9)),due=sum(np.maximum(old-x['third'][l:h],0.)),occupied=reserve.mean(),free=sum(reserve<=1.e-10),high=sum(q.max(1)>1.15000001),**r))
def decompose(c,k,use,fs):
    normal0,slow,buy,mix=fs
    x=[]
    for ph in ('full','pre','post','late'):
        l,r=segments[ph]
        vals=[y['nav'][r]/y['nav'][l] for y in fs]
        v0,v1,v2,v3=vals
        m=[(y['rows'][l:r,:3]-normal0['rows'][l:r,:3]).sum(0)*S for y in fs]
        x.append(dict(cost=c,key=k,series=use,phase=ph,exit=v1/v0-1,entry=v2/v0-1,both=v3/v0-1,interaction=v3*v0/v1/v2-1,exitCoin=m[1][0],exitSemi=m[1][1],exitThird=m[1][2],entryCoin=m[2][0],entrySemi=m[2][1],entryThird=m[2][2]))
    return x
def base_worker(c):
    u=officialM(c);results=[];delays=[];checks=[]
    for k in (B,P):
        for use in ['raw','risk']:
            if use=='risk'and k==B:continue
            size=1.075 if use=='raw'else float(fit(c,P)['scale'])
            tag=k if use=='raw' else k+'-risk'
            for mode in (['split']if use=='raw'else[])+['slow','entry']:
                x,t,m=replayN(c,k,spec(k),u,size,mode)
                if mode=='split':
                    y=bench(c,k,use,'half3')
                    checks.append(dict(cost=c,key=k,maxNav=max(abs(x['nav']/y['nav']-1)),maxTarget=np.max(abs(x['goal']-y['goal'])),maxThird=max(abs(x['third']-y['third']))))
                persist(clockO,c,tag,mode,x,t,m)
                print(c,tag,mode,flush=True)
    for k in (B,P):
        for use in ['raw','risk']:
            fs=[bench(c,k,use,mode)for mode in modes]
            for mode,x in zip(modes,fs):marked(c,x,mode,k,use,results)
            delays+=decompose(c,k,use,fs)
    for name,l in [('delay',delays),('results',results),('parity',checks)]:save(clockO,name+'-'+c,l)
def run():
    if check(clockO):return
    assert check(planN)
    freeze(clockO,'171-isolation',[planN,refdir,staged],dict(versions=[B,P],modes=modes,purpose='只慢卖出时第三仓减量成交一半、卖出当期不提前再部署；只慢买入时仅新增成交一半，按原资金审批。联合作用依原半量场景，先用相同两侧规则核对原路径。原油仍按原生执行。报告旧仓、归还、增强及相对终值。'))
    try:
        with ProcessPoolExecutor(2)as pool:list(pool.map(base_worker,costs))
        end(clockO,'两基准独立核对只减速一侧的影响。',selected=P)
    except Exception as e:failed(clockO,e);raise
if __name__=='__main__':run()
