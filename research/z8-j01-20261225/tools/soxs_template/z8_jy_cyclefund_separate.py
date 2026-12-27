"""Observation-only stress for the separate C, V and recovery switches."""
from .z8_jy_cyclefund_audit_r1 import *
paired34=loc34('separate')
def run():
    d.locally(begin34,v34=v34|{k:pid(k)for k in arms34})(paired34,'separate',dict(source=verified(A34),cases=tests,units=['JY34-C','JY34-V','JY36-R'],purpose='事后解释。检验加密单独减仓的压力成本是否仍有缺口，验证V7和修复单项得失。与原生和正常归档共用编号。'))
    boot();rows=[]
    for s,c in product(['normal',*tests],cost):
        b=read34(c,'JY33L',s)
        for k in ['JY34-C','JY34-V','JY36-R']:
            if s in ['normal','single']:x=read34(c,k,s)
            else:
                x=audit34(c,k,s);store(paired34/f'{s}-{c}-{k}.npz',**x)
            value=limits34(x);close,over=pressure28(x,*guard.scenes[-1][1:])
            rows.append(dict(key=k,case=s,cost=c,relative=x['nav'][-1]/b['nav'][-1]-1,calmar=funds.core.stats(x,b,0,1300)['calmar'],dd=max(1-x['cal']/np.maximum.accumulate(x['cal'])),auth=sum(value>=1),peak=max(value),close=sum(close>=1),over=sum(over>=1)))
        print(s,c,flush=True)
    rowsave(paired34,'compare.csv',rows);finish(paired34,dict(orders=False,forward=0));print(verified(paired34))
if __name__=='__main__':run()
