"""Diagnostic within round 5. Repeat the same registered neighbors under partial fills."""
from .z8_mtf_proof import *
side=home/'05b-fill-check'
def measure(x,mm,k,c,sc):
    indices=['pending','buy_first','tie_first','equity']
    seq=pressure(x)
    rates={j:seq[j] for j in ['fixed','submission','decision','equity']}
    rates.update({'minute_'+t:mm['peak_'+t] for t in indices})
    risk=np.maximum.reduce(list(rates.values()));worst=int(risk.argmax())
    rel=x['release'];i=max(0,worst-1)
    m=oldb.a.stat(x,parent(c,'129E',sc),0,N)
    return dict(key=k,cost=c,case=sc,hits=int(sum(risk>=1.)),peak=max(risk),worst=dates[cut+worst],type=max(rates,key=lambda key:rates[key][worst]),previous=dates[cut+i],extraV7=rel[i,24:27].sum()*S,previousReturned=rel[i,7],previousUsed=rel[i,9],relative=m['relative'],calmar=m['calmar'],dd=m['dd'],cagr=m['cagr'])
def run():
    if check(side):return
    assert check(d4) and check(d5)
    seal(side,'135-b',[plan,d4,d5],dict(observation='首轮低位保护常规安全但加密半量出现缺口，故追加两项原步幅邻档在半量情景的核查。不参与选择，不能据此升格。',scenario='half'),variants())
    try:
        rows=[]
        for c in costs:
            for k in new:
                for sc in ['normal','half']:
                    rows.append(measure(stresspath(c,k,sc),load(mfile(c,k,sc)),k,c,sc))
            for k,v in variants().items():
                rows.append(measure(data(c,k),load(mfile(c,k,'normal')),k,c,'normal'))
                x,t,mm=simulate(c,k,v,scene='half',minute=True)
                persist(side,c,k,'half',x,t,mm)
                rows.append(measure(x,mm,k,c,'half'))
        save(side,'stress',rows)
        finish(side,selected=lead())
    except Exception as err:failed(side,err);raise
if __name__=='__main__':run()
