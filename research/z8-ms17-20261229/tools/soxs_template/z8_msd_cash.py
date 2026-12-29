"""MS25. Separate the value of operating a third sleeve from the choice of ranking."""
from .z8_msd_review import *
V=HOME/'05-cash'
def qtr(day):
    return day[:4]+'Q'+str((int(day[5:7])-1)//3+1)
def quarters(c):
    u=np.diff(np.log(path(c,'D')['nav']/path(c,'22b')['nav']))
    tags=np.array([qtr(d)for d in dates[1:]])
    return {q:float(sum(u[tags==q]))for q in sorted(set(tags))}
def choice():
    wanted={'oneMonth':['2022-01']}
    for c in COST:
        v=quarters(c)
        order=sorted(v,key=v.get,reverse=True)
        for n in (1,3):
            w=sorted(set(t[:7]for t in dates[:-1]if qtr(t)in order[:n]))
            if w not in wanted.values():wanted[c+str(n)]=w
    return wanted
def runone(c):
    out=[];cash=path(c,'22b');base=path(c,'D')
    for label,calendar0 in choice().items():
        x=carry(c,'D',dict.fromkeys(calendar0,'22b'))
        ix=next(i for i,t in enumerate(dates)if t[:7]in calendar0)
        np.testing.assert_allclose(x['nav'][:ix+1],base['nav'][:ix+1],rtol=1.e-10)
        amt=(x['rows'][:,:3]-cash['rows'][:,:3]).sum(0)*S
        h.store(V/f'{c}-{label}.npz',**x)
        out.append(dict(cost=c,case=label,net=sum(amt),crypto=amt[0],v7=amt[1],third=amt[2],months=' '.join(calendar0),
                        vsD=x['nav'][-1]/base['nav'][-1]-1,**pair.compare(x,cash,'full')))
        print(label,c,flush=True)
    tab(V/f'{c}.csv',out)
def process():
    verify_run(P);mask=choice()
    versions=names|{f'Z8.MS25-{k}@1.0.0':v for k,v in mask.items()}
    lock(V,'25-cash',[P,D],dict(intent='看过正常结果之后的归因，不参与候选。MS02对第三仓留现的季度分布与排名差可能不同。先按收益结算季确定最大和前三正贡献，双成本取并集，再以这些月份的实际月初决策停建第三仓并按原规则退出，双核反馈全程重算。另验2022年1月整月留现。仍保留未用预留，不把预留全部送回双核。',config=mask,
        contribution={c:quarters(c)for c in COST},decision='只验证其余月份是否仍有收益，不用不同敞口的留现对照判断择时能力。',versions=versions))
    with ProcessPoolExecutor(2)as pool:list(pool.map(runone,COST))
    done(V,sets=mask)
if __name__=='__main__':
    try:process()
    except Exception as e:fail(V,e);raise
