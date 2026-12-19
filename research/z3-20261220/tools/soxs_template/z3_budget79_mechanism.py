"""Paired calendar and execution-capacity falsification. Diagnostic only."""
from .z3_budget79 import *
CHECK=ROOT/'z3-budget-79-mechanism_20261220'
def run():
    CHECK.mkdir(exist_ok=True)
    proto=read_json(OUT/'protocol.json')
    proto.update(strategy_id='z3-budget-79-mechanism',scoring='事后机制反证，不选参。相同预热规则，同额重开前后各318收益；前窗原生无HYPE。另保持400万账户不变，仅把可用分钟量放大40倍，模拟和10万相同初始参与容量。挂单和市场价格不变，保留最小量和分档约束。不可实盘使用。')
    proto['data_visibility'].update(plans=digest(OUT/'plans.json'),script=digest(Path(__file__)))
    jm.write_frozen(CHECK/'protocol.json',proto)
    plans=read_json(OUT/'plans.json')
    i=plans['dates'].index(HYPE);j=len(plans['dates'])-1
    _,_,raw=tape.load(plans['dates'])
    a,funding,terms,tick,lot,minimum,idx,groups,origin=raw
    results={};ledger={}
    lines=['# 同长度历史和模拟容量诊断','','|情景|成本|版本|累计|逐日回撤|成交覆盖|','|---|---|---|---|---|---|']
    for size,pre in [(100000,True),(4000000,True),(4000000,False)]:
        left,end=(i-(j-i),i) if pre else (i,j)
        dates=plans['dates'][left:end+1]
        shift=terms[left][0];finish=terms[end-1][3]
        sliced=[(t-shift,m-shift,o-shift,e-shift,h) for t,m,o,e,h in terms[left:end]]
        days=[[(d0,t-shift,m-shift,h,kind) for d0,t,m,h,kind in row] for row in groups[left:end]]
        prices=a[shift:finish].copy()
        if not pre:prices[:,:,4:]*=40
        data=(prices,funding[shift:finish],sliced,tick,lot,minimum,idx[(idx>=shift)&(idx<finish)]-shift,days,origin+shift*60000)
        label=('before' if pre else 'volume40')+str(size)
        results[label]={};ledger[label]={}
        for c,book in plans['plans'].items():
            t=results[label][c]={};l=ledger[label][c]={}
            for h in ([False] if pre else [True,False]):
                for cap in MAIN:
                    k=idof(h,cap);w,v=book[k]
                    m,b=engine.replay(data,dates,np.array(w[left:end+1]),np.array(v[left:end]),x.Z1.FEES[c],k,seed=size)
                    l[k]=b;t[k]=m
                    lines.append(f"|{label}|{c}|{k}|{m['total']:.2%}|{m['calendar_dd']:.2%}|{m['all']['coverage']:.2%}|")
                    print(lines[-1],flush=True)
    d.save(CHECK,proto,dict(results=results),ledger,lines)
if __name__=='__main__':run()
