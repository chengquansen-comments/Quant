"""Fixed tests. Historical diagnostics do not constitute deployment authority."""
from .z8_mtt_robust import *
def verdict(k):
    ret=[]
    def gate(label,flag,note):
        ret.append(dict(key=k,gate=label,status=rb.gate(flag),rule=note))
    def every(rr,fn,size=2):return all(fn(q)for q in rr)if len(rr)==size else None
    def pos(q):return float(q['relative'])>0 and float(q['excessCM'])>0
    q0=pick(table(metrics,'metrics'),key=k)
    w=pick(table(metrics,'windows'),key=k)
    z0=pick(table(metrics,'concentration'),key=k)
    p0=pick(table(stress,'comparison'),key=k)
    hits=table(stress,'union')
    for mode in ('joint','clean'):
        gate(mode+'-fit',every(pick(table(fit,'scales'),mode=mode,key=k),lambda v:v['matched']=='1'),'开发共同收盘波动匹配相对误差不超过0.5%')
    v=pick(q0,phase='full',mode='raw')
    gate('material',all(float(q['cagr'])-float(q['refYear'])>=.20 for q in v)or all(float(q['refDD'])-float(q['dd'])>=.05 for q in v),'原倍率双成本年化加20点或最大回撤少5点')
    for mode in ['raw','joint','clean']:
        for ph in (['full','actual','pre','late','dual','post'] if mode!='clean'else ['actual','late','dual','post']):
            label=mode+'-'+ph
            gate(label,every(pick(q0,mode=mode,phase=ph),lambda q:pos(q)and float(q['dd'])<=float(q['refDD'])+1.e-10 and float(q['sortino'])>=float(q['refSort'])-1.e-10),'终值、Calmar双胜且日历回撤及索提诺不退')
            if ph in ['full','actual','post','dual','late']:
                for width in (126,252):
                    rows=pick(w,phase=ph,mode=mode,width=width)
                    gate(label+'-'+str(width),every(rows,lambda q:q['status']==rb.PASS,4)if rows and min(int(q['n'])for q in rows)>=4 else None,'首端和末端对齐各至少四个完整窗，双档胜率均不低于60%')
            if ph in ['full','actual','late','post']:
                for scope in ['events','fixed63']:
                    rows=pick(z0,phase=ph,mode=mode,group=scope)
                    gate(label+'-'+scope,every(rows,lambda q:float(q['top1'])<=.30 and float(q['top3'])<=.60) if rows and min(int(q['positive'])for q in rows)>=5 else None,'正段至少5个，最大不超过30%，前三不超过60%')
        for ph in (['actual','late']if mode=='clean'else ['full','actual','late']):
            gate(mode+'-'+ph+'-delay',every(pick(p0,mode=mode,phase=ph,scene='single'),pos),'同延迟一次终值及Calmar双胜')
        for n in (6,8):
            group=pick(hits,phase='actual',count=n)
            gate(mode+'-'+str(n)+'-risk',every(pick(group,key=k),lambda q:int(q['hits'])==0),'1.3倍冲击按日合并无资金缺口')
            if n==6:gate(mode+'-heavy',every(pick(group,key=k),lambda q:int(q['heavy'])<=int(one(group,key=B+'-'+mode,cost=q['cost'])['heavy'])),'1.5倍固定本金六场景缺口日不高于同条件对照')
    cases=table(challenge,'tests')
    for ph in ['full','actual','late']:
        near=[q for q in pick(cases,key=k,phase=ph)if q['case'] in ('L','H')]
        gate('near-'+ph,sum(all(float(r['excessCM'])>0. for r in pick(near,case=v))for v in ['L','H'])/2>=.70 if len(near)==4 else None,'上下20%强度邻档至少70%满足双成本Calmar提高')
        for n in (1,3):
            v=[q for q in pick(cases,key=k,phase=ph)if q['case']in ['main'+str(n),'stress'+str(n)]]
            gate('remove-'+ph+'-'+str(n),every(v,pos,4),'分别撤回主压最佳或前三段，双档终值和Calmar仍胜')
    for n in ['roll','expand']:
        gate(n+'-all',every(pick(cases,key=B,phase='walk',case=n),lambda q:float(q['excessCM'])>0),'三路径含代理开发、历史按时间重选后Calmar双胜')
        gate(n+'-clean',every(pick(table(robust,'switch'),key=n,phase='late'),lambda q:float(q['excessCM'])>0),'补充去代理学习，后487期重选后Calmar双胜')
    for ph in ['full','actual','dual','pre','post','late']:
        gate('PBO-'+ph,float(one(table(robust,'pbo'),scope='union',phase=ph,n=8)['pbo'])<=.20,'八块累计选择风险不超过20%')
        gate('DSR-'+ph,every(pick(table(robust,'dsr'),phase=ph,key=k),lambda q:min(float(q['iid']),float(q['adjusted']))>=.95),'双档含自相关修正DSR至少95%')
    gate('unseen',None,'前序家族存在中断和事后解释，累计统计只作历史诊断。独立前瞻不作门槛。')
    return ret
def run():
    if sealed(audit):return
    prev=[plan,raw,fit,stress,challenge,signal,robust,metrics]
    assert all(sealed(f)for f in prev)
    freeze(audit,prev,dict(note='两个版本逐项披露，不按后段换参或改选。预设门槛同一标准。'))
    try:
        results={k:verdict(k)for k in cand}
        csvout(audit,'gates',sum(results.values(),[]))
        end(audit,verdict={k:rb.verdict({r['gate']:r['status']for r in v})for k,v in results.items()})
    except Exception:fail(audit);raise
if __name__=='__main__':run()