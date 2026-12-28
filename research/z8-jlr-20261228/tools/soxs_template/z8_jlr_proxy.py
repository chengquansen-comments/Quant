"""Secondary path with unlevered deep recovery, no new SOXL call below the slow average."""
from .z8_jlr_sector import *
other=outp('proxy')
more={'proxy':(.15,2,True,'settle'),'lower':(.10,2,True,'settle'),'deeper':(.20,2,True,'settle'),'stay':(.15,2,True,'slope'),'light':(.15,2,True,'settle')}
def unlever(k,r,weak,prev,age):
    if r['above200']:return direction(k,r,weak,prev,age)
    if r['top']:return 'TOP','SPY',.9
    dd=more[k][0]
    if r['dd']<dd or r['bull']and weak:return 'CASH',None,0.
    ok=r['above20'] and (k!='stay' or r['rising20'])
    if not ok:return 'DEFENSE','SMH',.5
    b=.5 if prev not in ['ADD','DEEP'] else .75 if prev=='ADD'else .99
    return ('DEEP' if prev=='ADD' or prev=='DEEP' else 'ADD'),'SMH',b
def test():
    freeze0(other,'proxy',{'JLR-V-'+k:v for k,v in more.items()},dict(reason='首轮出现无原始工具系数的日期，二轮保留长线下回升后恢复到一倍行业股的权限，用原系统SMH等效SOXS空头映射。保留原有信号时钟，初次0.5，第二次0.75，之后0.99。仍缺系数须单列。'),[V])
    sv.boot37();schemes.update(more)
    sv.rules.update({k:sv.design('middle',up=1.25,down=.75)|dict(mode=k)for k in more})
    sv.rules['light'].update(up=1.4,gross=.95)
    runner=sv.bind(sv.runone,vector=sv.bind(vector,direction=unlever))
    rows=[]
    for c in cost:
        with np.load(SV/'inside/paths.npz')as z:
            ix=next(v['i']for v in read_json(SV/'inside/index.json')if v['case']=='normal'and v['cost']==c and v['key']==sv.v7)
            mask=abs(z[f'{ix}_exp'][-1301:])<1e-11
        for k in more:
            a=runner((c,k,'normal',None));e=a['exp'][-1301:];missing=mask&(abs(e)>1.e-10)
            f=f'{c}-{k}.npz';store(other/f,x=a['x'][-1301:],e=e)
            rows.append(dict(key=k,cost=c,file=f,missing=missing.sum(),multiple=a['x'][-1,0]/a['x'][-1301,0]))
            print(rows[-1],flush=True)
    rowsave(other,'index.csv',rows);finish(other,dict(orders=False,forward=0));print(verified(other))
if __name__=='__main__':test()

