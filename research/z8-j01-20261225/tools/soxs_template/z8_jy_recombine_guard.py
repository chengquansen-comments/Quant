"""Post hoc JY33: evaluate an incremental risk ceiling on JY31D crypto submissions."""
from .z8_jy_recombine_audit_r1 import *
D33=loc28('entry')
tests33=['JY33','JY33H','JY33L']
def instrument(c,s,k):
    line={'JY33':.85,'JY33H':.90,'JY33L':.80,'check':1.e4}[k]
    old={};records=[]
    def remember(i,carry,report,common,total):
        v=guard.stack(carry[4:]/total,common[4:]*(1-report['reserve']))
        old[i]=v,max(report['prior'],report['goal'])
    def limit(i,f0,held,add,eq):
        u,t=old[i]
        def check(f):
            x=guard.cleared(held,add,f,eq);x[4:]=u
            return guard.stress(x,t)
        before=check(f0);f=f0
        if before>line+1.e-10 and np.any(abs(add[:4])>1.e-10)and f0>0:
            lo=0.;hi=f0
            if check(0.)<line:
                for _ in range(16):
                    mid=(lo+hi)/2
                    if check(mid)<=line:lo=mid
                    else:hi=mid
            f=lo
        assert 0<=f<=f0
        records.append([i,f0,f,before,check(f),(f0-f)*sum(abs(add[:4]))*eq])
        return f
    src=inspect.getsource(build)
    src=src.replace("age_sim=sim28('age')","age_sim=age_sim33")
    src=src.replace("    src=src.split('    x=quote.observe", """    src=src.replace("row=step.last=call.last","row=step.last=call.last;remember(i,carry,row,common,eq)")
    env.update(remember=remember)
    src=src.split('    x=quote.observe""")
    env=dict(globals(),remember=remember,age_sim33=d.locally(special(),limit33=limit))
    exec(compile(src,'<JY33 order>','exec'),env)
    x=env['build'](c,'JY31D',s)
    x['limits']=np.array(records)
    return x
@lru_cache(None)
def special():
    src=inspect.getsource(sim28.__wrapped__)
    token="    g=dict(vars(guard if"
    assert src.count(token)==1
    src=src.replace(token,"    src=src.replace(token, \"    change('            unconstrained=(planned-held)*eq/px', '            f=limit33(i,f,held,planned-keep,eq)\\\\n            unconstrained=(planned-held)*eq/px')\\n\"+token)\n"+token)
    env=dict(globals());exec(compile(src,'<JY33>','exec'),env)
    return env['sim28']('age')
def run():
    start(D33,'new',dict(sources={f.name:verified(f)for f in [P,S3,Z,K]},test='看到JY31D加密新仓期的新增缺口后追加反证。条件不变，只把JX138的提交时限制新增机制改成绝对85%上限，80/90为敏感性。每笔原订单审批后、成交前，以申报时实际持仓、原获批增量、旧新V7和第三仓占用验1.3倍冲击，拒绝超额新增，减仓照常。不能消除旧仓或随后跳空。绝不直接采用，计入本轮路径。',extra={k:'Z8.'+k+'@0.1.0'for k in tests33}))
    boot();idx=[]
    for s in ['normal','single','half','stuck']:
        for c in cost:
            if s=='normal':
                a=instrument(c,s,'check');b=read28(c,'JY31D')
                for n in ['book','nav','cal']:np.testing.assert_allclose(a[n],b[n],rtol=1.e-10,atol=1.e-6)
            for k in tests33 if s=='normal'else ['JY33']:
                x=instrument(c,s,k);f=f'{c}-{s}-{k}.npz';store(D33/f,**x);idx.append(dict(cost=c,key=k,case=s,file=f))
                print(f,len(x['limits']),flush=True)
    rowsave(D33,'index.csv',idx);finish(D33,dict(paths=len(idx),orders=False,forward=0));print(verified(D33))
if __name__=='__main__':run()
