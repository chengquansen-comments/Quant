"""PBO, DSR and independent failure flags. Never mix fitted benchmarks into the raw trial set."""
from .z8_jms111x_metrics import *
from . import z8_jms111x_metrics as metrics,z8_jms111x_verify as test
from collections import Counter
def at(rows,**selectors):
    return [r for r in rows if all(r[k] in s.split() for k,s in selectors.items())]
def decision(ok):return '证据不足'if ok is None else '通过' if ok else '未通过'
def number(row,k):
    return float(row[k]) if row.get(k) not in ('',None)else np.nan
def union(tab):
    archived=load(lineage.L/'families.npz')
    labels=[];cols={c:[]for c in costs}
    current=load(metricdir/'net.npz')
    names0=list(current['keys'])
    for key in [B,*family,C]:
        labels.append(key)
        for c in costs:cols[c].append(current[c][:,names0.index(key)])
    for key in dict.fromkeys([*oldstress,*winners()]):
        for suffix in 'LH':
            labels.append(key+suffix)
            for c in costs:
                x=load(pathfile(early if key in oldstress else challenge,c,key+'-'+key+suffix))
                cols[c].append(prev.ret(x))
    mat={c:np.column_stack(cols[c])for c in costs}
    allnames=list(archived['keys'])+labels[1:]
    merged={c:np.column_stack([archived[c],mat[c][:,1:]]) for c in costs}
    assert read(lineage.L/'results.json')['results']['msUnique']==read(lineage.L/'results.json')['results']['unionUnique']
    for name0,ds,paths,trials in [('new',labels,mat,len(labels)),('all',allnames,merged,750+len(labels)-1)]:
        for ph in ['full','late','design','pre','post']:
            l,h=segments[ph]
            seen={};keep=[];ids0=[]
            for idx,key in enumerate(ds):
                sig=b''.join(np.rint(paths[c][l:h,idx]*1e10).astype('i8').tobytes()for c in costs)
                if sig not in seen:seen[sig]=len(keep);keep.append(idx)
                ids0.append(seen[sig])
                tab['columns'].append(dict(scope=name0,phase=ph,key=key,representative=ds[keep[seen[sig]]]))
            x={c:paths[c][l:h,keep]for c in costs}
            for n in [6,8]:
                pb=rb.audit.pbo(x,n,[ds[j]for j in keep])
                winners0=Counter(v['winner']for v in pb['splits'])
                tab['pbo'].append(dict(scope=name0,phase=ph,n=n,total=trials,rows=len(ds),unique=len(keep),pbo=pb['pbo'],ties=sum(s['rank_fraction']==.5 for s in pb['splits']),choices=str(winners0.most_common(4))))
                for row in pb['splits']:tab['splits'].append(dict(scope=name0,phase=ph,n=n,**row))
            for k in family:
                for c in costs:
                    z0=rb.dsr(x[c],ids0[ds.index(k)],trials)
                    tab['dsr'].append(dict(scope=name0,phase=ph,cost=c,key=k,trials=trials,**(z0 or {})))
    z.store(audit/'matrix.npz',keys=np.array(labels),**mat)
def evaluate(tab,key):
    def put(label,truth,description):
        tab['gates'].append(dict(key=key,criterion=label,status=decision(truth),explanation=description))
    m0=at(table(metricdir,'metrics'),key=key)
    def both(rows,func):return all(func(row)for row in rows) if len(rows)==2 else None
    put('fit',all(float(fitinfo()[c,key]['err'])<=.005 for c in costs),'开发净波动误差不超过0.5%')
    for mode in ['raw','risk']:
        for ph in ('full','pre','post','late'):
            rec=at(m0,mode=mode,phase=ph)
            put(mode+'-'+ph,both(rec,lambda r:float(r['excessCM'])>1.e-10 and float(r['relative'])>=-1.e-10 and float(r['dd'])<=float(r['refDD'])+1.e-10 and float(r['sortino'])>=float(r['refSort'])-1.e-10),'主压Calmar提高，收益与索提诺不降，日历回撤不扩大')
            if ph=='full' and mode=='raw':
                put('size',all(float(r['cagr'])-float(r['refYear'])>=.20 for r in rec)or all(float(r['refDD'])-float(r['dd'])>=.05 for r in rec),'双档年化高20点或回撤少5点')
        for ph in ['full','pre','post']:
            for width in ['126','252']:
                rec=at(table(metricdir,'windows'),key=key,mode=mode,phase=ph,n=width)
                put(mode+'-windows-'+ph+'-'+width,all(r['status']==rb.PASS for r in rec)if len(rec)==4 and all(int(r['count'])>=4 for r in rec)else None,'首尾胜率均至少60%，每项至少4窗')
        for group in ['events','blocks']:
            rec=at(table(metricdir,'concentration'),mode=mode,group=group,key=key)
            put(mode+'-'+group,both(rec,lambda r:number(r,'top1')<=.30 and number(r,'top3')<=.60) if all(int(r['positive'])>=5 for r in rec)else None,'独立正事件至少五个，最大30%、前三60%')
        rows0=at(table(challenge,'safety'),mode=mode,key=key)
        put(mode+'-margin',both(rows0,lambda r:int(r['hits'])==0 and int(r['heavy'])<=int(r['refHeavy'])),'六情景1.3无缺口，1.5不增加固定本金超限日')
        for sc in ['single','half','half3','stuck','omit']:
            rec=at(table(challenge,'stress'),mode=mode,key=key,phase='full',case=sc)
            put(mode+'-'+sc,both(rec,lambda r:number(r,'relative')>=-1e-10 and number(r,'excessCM')>0.),'相同情景双成本净值不降，Calmar改善')
    for scope0 in ['new','all']:
        for ph in ['full','pre','post','late']:
            rec=next(r for r in tab['pbo'] if r['scope']==scope0 and r['phase']==ph and r['n']==8)
            put(scope0+'-pbo-'+ph,rec['pbo']<=.20,'八块组合对称交叉验证不超过20%')
        rec=at(tab['dsr'],scope=scope0,phase='full',key=key)
        put(scope0+'-DSR',both(rec,lambda r:min(r.get('iid',0.),r.get('adjusted',0.))>=.95),'普通与自相关修正DSR均至少95%')
    runs=table(challenge,'walk')
    for method in ['roll','expand']:
        for q in (key[0],'all'):
            rows0=at(runs,key=q,case=method)
            put(method+'-'+q,both(rows0,lambda r:number(r,'excessCM')>0),'按时间重选后两档Calmar都提升')
    rec=at(runs,key=key,kind='near')
    put('near',all(float(r['excessCM'])>0 for r in rec)if len(rec)==4 else None,'2档均胜出方可达70%')
    for n in ['1','3']:
        r0=at(runs,key=key,case='main'+n+' stress'+n)
        put('omit'+n,all(number(r,'relative')>0 and number(r,'excessCM')>0 for r in r0)if len(r0)==4 else None,'撤销最大或前三正收益组后仍同时改善')
    put('history',None,'原历史试验族记数与路径数不同，保留缺口和中断尝试。前瞻不计分。')
def run():
    if (audit/'results.json').exists():return check(audit)
    for p in [book,short,metricdir,challenge,lineage.L]:check(p)
    seal(audit,'statistics',[book,short,metricdir,challenge,lineage.L,early],
        dict(correction='首十轮与扩展共同验收，MS历史729列去重698，既有JMS历史119列同窗沿用，首批与本次已跑邻档保留。DSR按旧748加2项未完和新增路径次数含相同信号计。历史列不全只作诊断。',metrics=digest(Path(metrics.__file__)),checks=digest(Path(test.__file__))),__file__)
    tabs=defaultdict(list);union(tabs)
    for key in winners():evaluate(tabs,key)
    for k,v in tabs.items():csvout(audit,k,v)
    done(audit,passed=[],history='seen',verdict={key:rb.verdict({r['criterion']:r['status']for r in tabs['gates'] if r['key']==key})for key in winners()})
if __name__=='__main__':
    try:run()
    except Exception:fail(audit);raise
