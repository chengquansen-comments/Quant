"""Secondary common-capital validation. Keep the original target history and reset only execution."""
from .z3_budget79 import *
from . import z3_budget79 as sim
CHECK=ROOT/'z3-budget-79-size_20261220'
def run():
    CHECK.mkdir(exist_ok=True)
    proto=read_json(OUT/'protocol.json')
    proto.update(strategy_id='z3-budget-79-size',scoring='补充诊断，固定2025-09-05同一起始10万、100万、400万和Z3.62.2开账规则，保留全部策略信号预热。仅比较固定0、10、20、60与两底仓，检验复利规模和留单记忆，不用于选参。')
    proto['data_visibility'].update(plans=digest(OUT/'plans.json'),script=digest(Path(__file__)))
    proto['parameters']['sizes']=[100000,1000000,4000000]
    jm.write_frozen(CHECK/'protocol.json',proto)
    plans=read_json(OUT/'plans.json')
    i=plans['dates'].index(HYPE);dates=plans['dates'][i:]
    _,_,all_data=tape.load(plans['dates'])
    a,funding,terms,tick,lot,minimum,idx,groups,origin=all_data
    shift=terms[i][0]
    sliced=[(t-shift,m-shift,o-shift,e-shift,h) for t,m,o,e,h in terms[i:]]
    days=[[(d0,t-shift,m-shift,h,kind) for d0,t,m,h,kind in row] for row in groups[i:]]
    data=(a[shift:],funding[shift:],sliced,tick,lot,minimum,idx[idx>=shift]-shift,days,origin+shift*60000)
    results={};ledger={}
    lines=['# 同额重开检验','','|成本|版本|累计|年化|逐日回撤|共同Calmar|','|---|---|---|---|---|---|']
    for c,book in plans['plans'].items():
        t=results[c]={};l=ledger[c]={}
        for size in proto['parameters']['sizes']:
            for h in [True,False]:
                for cap in [-1,*MAIN]:
                    k=f'{size}-'+idof(h,cap)
                    w,v=book[idof(h,cap)]
                    a,b=engine.replay(data,dates,np.array(w[i:]),np.array(v[i:]),x.Z1.FEES[c],BASE if cap==-1 else k,seed=size,full=True)
                    l[k]={key:b[key] for key in ['nav','gross','calendar','events']}
                    a['fee']=float(-sum(row[10] for row in b['ledger']))
                    a['turn']=float(sum(row[11]/row[2] for row in b['ledger']))
                    t[k]=a
                    lines.append(f"|{c}|{k}|{a['total']:.2%}|{a['cagr']:.2%}|{a['calendar_dd']:.2%}|{a['calmar']:.2f}|")
                    print(lines[-1],flush=True)
    d.save(CHECK,proto,dict(results=results),dict(dates=dates,paths=ledger),lines)
if __name__=='__main__':run()
