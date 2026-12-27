"""JY27 cross-check. Ex post constant notional controls, no parameter choices by return."""
from .z8_jy_absorb_audit_r1 import *
from .z8_jy_absorb_demand import B24
M=jy('match')
extra23=['fresh','persist']
def get23(c,k,s):
    if s in extra23:return named(B24,f'normal-{c}-{k}-{s}.npz')
    return load23(c,k,s)
def run():
    start23(M,'matched',dict(parent=verified(U),extra=verified(B24),aim='主表已见，针对单仓V7、标准分步、收缩留现、独立势能和真实新增限制，另用同版本即时回流的双核目标及V7贡献同比缩小，重算第三仓、保证金、实际成交和库存，匹配全窗平均总名义。先按双核平均名义求比例，用名义差最多确定性修正4次，偏差须在0.10个百分点内，不用收益挑比例。系数用了事后均值，仅归因。',versions=['Z8.JY27-match-'+k+'-'+s+'@0.1.0'for k,s in product(parents,['semi','stage','buffer','energy','fresh'])]))
    boot();checks=[];scores=[]
    src=source().replace('w=w.copy();u=u.copy()','w=w.copy()*factor;u=u.copy()*factor')
    assert 'factor' in src
    env=dict(globals());exec(compile(src,'<JY27 scale>','exec'),env)
    avg=lambda x:x['book'][:,8].mean()/size
    for s,k,c in product(['semi','stage','buffer','energy','fresh'],parents,cost):
        parent=load23(c,k,'all');x=get23(c,k,s)
        den=parent['book'][:,6:8].sum(1).mean()/size
        q=1-(avg(parent)-avg(x))/den
        for i in range(4):
            env['factor']=float(min(1,q))
            z=env['play'](c,candidates[k])
            err=avg(z)-avg(x)
            checks.append(dict(cost=c,key=k,mode=s,step=i+1,factor=env['factor'],error=err))
            if abs(err)<=.001:break
            q-=err/den
        store(M/f'{c}-{k}-{s}.npz',nav=z['nav'],cal=z['cal'],book=z['book'])
        for ph,l,h in spans:
            a=funds.core.stats(x,z,l,h);b=funds.core.stats(z,z,l,h)
            scores.append(dict(key=k,cost=c,mode=s,period=ph,ok=int(abs(err)<=.001),gap=err,factor=env['factor'],relative=a['relative'],ddChange=a['dd']-b['dd'],cmDiff=a['calmar']-b['calmar']))
        print(k,c,s,err,flush=True)
    rowsave(M,'iterations.csv',checks);rowsave(M,'paired.csv',scores)
    finish(M,dict(orders=False,forward=0));print(verified(M))
if __name__=='__main__':run()
