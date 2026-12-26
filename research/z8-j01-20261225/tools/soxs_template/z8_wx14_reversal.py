"""Falsification around the actual entry preceding the largest benefit. Replay, never delete realized returns."""
from .z8_wx14_add_check import *
from .z8_wx06_eval import cal,risk
eventdir=R/'z8-wx14-reversal_20261226'
def run():
    eventdir.mkdir(exist_ok=True)
    ds=read_json(du.signal.sleeves/'ledger.json')['main']['dates']
    spans0={'oct':('2021-10-25','2021-10-29'),'jul':('2025-07-23','2025-07-28'),'both':None,'cold21':(ds[0],ds[21])}
    tasks=[]
    for k,b,code in product(center,['J01','X50-110'],spans0):
        if b!='J01'and code!='oct':continue
        p={}
        for tag in (['oct','jul']if code=='both'else [code]):
            l,h=spans0[tag];p[ds.index(l)]=b;p[ds.index(h)]=k
        tasks.extend((k,b,code,c,p)for c in cost)
    p=read_json(out/'protocol.json')
    p.update(strategy_id='Z8.WX14-reversal',data_visibility=dict(parent=verified(out),script=digest(Path(__file__))))
    p['parameters'].update(events0=spans0,tasks=tasks,posthoc='后验定位。2021年10月27日收益差来自10月25日起两次建仓。按信号日期左闭右开，整段换回对照后按实际库存接续。另撤2025年7月大额建仓与清仓、联合撤销及前21个决策。验证集中性，不改变主验收。')
    freeze(eventdir,p);base.boot(base.prepare())
    rec=[];nav=[];daily=[]
    for k,b,code,c,sch in tasks:
        a=execute(c,k,sch=sch)
        ref=np.load(path(b,c))['nav']
        rec.append(dict(key=k,base=b,cost=c,event=code,rel=a.nav[-1]/ref[-1]-1,dd=risk(a.calendar)['dd'],cal_change=cal(a.nav,ds)-cal(ref,ds)))
        nav.append(a.nav);daily.append(a.calendar)
    rowsave(eventdir,'reversal.csv',rec);store(eventdir/'paths.npz',nav=np.stack(nav),cal=np.stack(daily))
    finish(eventdir,dict(paths=len(rec),forward=0));print(verified(eventdir))
if __name__=='__main__':run()
