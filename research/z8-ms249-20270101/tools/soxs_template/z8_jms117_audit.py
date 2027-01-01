"""Common Z8 statistical review. Historical selection and unobserved outcomes stay separate."""
from .z8_jms117_metrics import *
from . import z8_jms117_metrics as metrics,z8_jms111x_audit as previous
from collections import Counter
from . import z8_jms117_common as normalization
first=last.new
oldAudit=h.A
def pick(seq,**kw):return [q for q in seq if all(q[k] in v.split()for k,v in kw.items())]
def daily(x):return np.diff(x["nav"])/x["nav"][:-1]
def summary(tab):
    past0=load(lineage.L/'families.npz');original=load(first/'05-audit/matrix.npz');base=load(M0/'returns.npz')
    labels=list(past0['keys'])+list(original['keys'])[1:]
    prev={c:np.column_stack([past0[c],original[c][:,1:]])for c in costs}
    assert len(labels)==1057 and len(lineage.unique(prev))==903
    olddata=load(oldAudit/'local.npz')
    labels+=['old/'+t for t in olddata['keys'][1:]]
    prev={c:np.column_stack([prev[c],olddata[c][:,1:]])for c in costs}
    assert len(labels)==1173 and len(lineage.unique(prev))==1019
    labels0=[B,*trials,*diag]
    idx=[list(base['keys']).index(k)for k in labels0]
    current={c:base[c][:,idx]for c in costs}
    for k in reps():
        for l in 'LH':
            tag=k+l;labels0.append(tag)
            for c in costs:
                match0=next(r for r in table(T,'tests')if r['key']==k and r['cost']==c and r['case']==tag)
                source0=match0['source']
                if source0 in [k,B]:y=retrieve(c,source0)[0]
                else:y=load(pf(T,c,k+'-'+source0))
                current[c]=np.column_stack([current[c],np.diff(y['nav'])/y['nav'][:-1]])
    names=labels+labels0[1:];combo={c:np.column_stack([prev[c],current[c][:,1:]])for c in costs}
    equal={c:np.column_stack([daily(riskpair(c,k)[0]) if k!=B else daily(host(c)) for k in [B,*trials]])for c in costs}
    for scope,ls,cols,num in [('current',labels0,current,len(labels0)),('risk',[B,*trials],equal,len(labels0)),
                             ('previous',labels,prev,1075),('union',names,combo,1075+len(labels0)-1)]:
        for phase in ('full','design','pre','post','late'):
            if scope=='previous'and phase!='full':continue
            l,h=clock[phase]
            keep=[];seen={};order=[]
            for j,name in enumerate(ls):
                seq=tuple(np.rint(cols[c][l:h,j]*1e10).astype('i8').tobytes()for c in costs)
                if seq not in seen:seen[seq]=len(keep);keep.append(j)
                order.append(seen[seq])
                tab['family'].append(dict(scope=scope,phase=phase,key=name,representative=ls[keep[seen[seq]]]))
            data0={c:cols[c][l:h,keep]for c in costs}
            for n in [6,8]:
                result=rb.audit.pbo(data0,n,[ls[t]for t in keep])
                row=dict(scope=scope,phase=phase,n=n,trials=num,columns=len(ls),unique=len(keep),pbo=result['pbo'],ties=sum(r['rank_fraction']==.5 for r in result['splits']),choices=str(Counter(x0['winner']for x0 in result['splits']).most_common(4)))
                if scope=='previous':
                    old0=pick(table(oldAudit,'pbo'),scope='union',phase='full',n=str(n))[0]
                    assert abs(float(old0['pbo'])-result['pbo'])<1.e-12
                tab['pbo'].append(row)
                tab['splits'].extend(dict(scope=scope,phase=phase,n=n,**r)for r in result['splits'])
            if scope!='previous':
                for k in trials:
                    for c in costs:
                        v=rb.dsr(data0[c],order[ls.index(k)],num)
                        tab['dsr'].append(dict(scope=scope,phase=phase,key=k,cost=c,tries=num,**(v or {})))
    z.store(A/'local.npz',keys=np.array(labels0),**current)
def gates(tab,k,source0):
    at0=lambda tag,**kw:pick(source0[tag],key=k,**kw)
    def condition(tag,u,note):
        tab['gates'].append(dict(key=k,gate=tag,verdict='证据不足'if u is None else '通过'if u else '未通过',detail=note))
    def both(rr,fn):return all(fn(x)for x in rr)if len(rr)==2 else None
    condition('fit',all(float(fitinfo()[c,k]['err'])<=.005 for c in costs),'开发波动相对误差不超过0.5%')
    for mode in ['raw','risk']:
        for ph in ['full','pre','post','late','actual']:
            rr=at0('metrics',mode=mode,phase=ph)
            condition(mode+'-'+ph,both(rr,lambda r:float(r['relative'])>=-1.e-10 and float(r['excessCM'])>1.e-10 and float(r['dd'])<=float(r['refDD'])+1.e-10 and float(r['sortino'])>=float(r['refSort'])-1.e-10),'主压净收益和索提诺不退、最大回撤不深、Calmar改善')
            if ph=='full':
                condition(mode+'-target',both(rr,lambda r:float(r['cagr'])>=2*float(r['refYear']) and float(r['dd'])<=.95*float(r['refDD'])),'年化翻倍且回撤相对减少5%')
                condition(mode+'-point-target',both(rr,lambda r:float(r['cagr'])>=1+float(r['refYear']) and float(r['dd'])<=float(r['refDD'])-.05),'另列年化增加100点且回撤减少5点')
        for n in ['126','252']:
            for ph in ['full','pre','post']:
                rr=at0('windows',mode=mode,n=n,phase=ph)
                condition(mode+'-'+ph+'-'+n,all(r['status']==rb.PASS for r in rr)if len(rr)==4 and min(int(t['count'])for t in rr)>=4 else None,'非重叠首尾对齐各60%')
        for group in ('events','blocks'):
            rr=at0('concentration',group=group,mode=mode)
            condition(mode+'-'+group,both(rr,lambda r:float(r['top1'])<=.3 and float(r['top3'])<=.6)if len(rr)==2 and min(int(r['positive'])for r in rr)>=5 else None,'最大正段30%、前三60%，正段至少5个')
        condition(mode+'-pressure',both(at0('stress',mode=mode),lambda r:int(r['hits'])==0 and int(r['heavy'])<=int(r['refHeavy'])),'1.3倍无缺口且固定1.5倍不多于正式版')
        for sc in scenes[1:]:
            rr=at0('scenarios',phase='full',mode=mode,case=sc)
            condition(mode+'-'+sc,both(rr,lambda r:float(r['relative'])>=0 and float(r['excessCM'])>0),'相同情景两档均保收益与Calmar')
    for ph in ('full','pre','post','late'):
        for pop in ('current','union'):
            v=next(row['pbo']for row in tab['pbo']if row['scope']==pop and row['phase']==ph and row['n']==8)
            condition(pop+'-pbo-'+ph,v<=.2,'八块PBO≤20%')
    for pop in ('current','union'):
        arr=pick(tab['dsr'],scope=pop,key=k,phase='full')
        condition('dsr-'+pop,both(arr,lambda r:min(r['iid'],r['adjusted'])>=.95),'普通和自相关校正DSR至少95%')
    rr=at0('tests',type='near')
    condition('near',all(float(v['excessCM'])>0 for v in rr)if len(rr)==4 else None,'相邻档至少70%双档改善')
    for n in [1,3]:
        rr=at0('tests',case=f'main{n} stress{n}')
        condition('withdraw'+str(n),all(float(r['relative'])>0 and float(r['excessCM'])>0 for r in rr)if len(rr)==4 else None,'逐成本撤销最佳或前三，净值及Calmar仍改善')
    for mode in ['roll','expand']:
        rr=pick(source0['tests'],case=mode,key='W')
        condition('walk-'+mode,both(rr,lambda r:float(r['excessCM'])>0),'100项与母版时序重选，精简版不回填')
    condition('past',None,'旧族仍有计数与清单缺口，累计值仅作诊断。未用独立前瞻作否决。')
def run():
    if (A/'results.json').exists():return check(A)
    for _ in range(180):
        if all((p/'results.json').exists()for p in [normalization.U0,normalization.F0]):break
        if any((p/'failed_run.json').exists()for p in [normalization.U0,normalization.F0]):raise ValueError('需先复核压力口径')
        time.sleep(6)
    normalization.run()
    for p in [T,M0,E,lineage.L,first/'05-audit',oldAudit,normalization.W0]:check(p)
    writestage(A,'audit',[T,M0,E,lineage.L,first/'05-audit',oldAudit,normalization.W0],dict(stress='同口径去除重复缓冲后再核实1.3倍压力，原缓冲警戒单列，不改变审批与成交。',scope='原始按100候选与10简化和实际复核邻域全部计入，累计使用上轮1173列和1075计数，加7条新口径对照、旧中断保留。另列配平后仅本轮候选净收益矩阵，对照配平倍率只用于成对考核。分段使用同一开发期倍率。'),__file__)
    out=defaultdict(list);summary(out)
    u={n:table(M0,n)for n in ['metrics','windows','concentration']}
    u.update({n:table(T,n)for n in ['stress','scenarios','tests']})
    u['stress']=table(normalization.W0,'summary')
    for k in reps():gates(out,k,u)
    for n,lines in out.items():csvout(A,n,lines)
    done(A,judgement={k:rb.verdict({r['gate']:r['verdict']for r in out['gates']if r['key']==k and not r['gate'].endswith('-point-target')})for k in reps()})
if __name__=='__main__':
    try:run()
    except Exception:fail(A);raise