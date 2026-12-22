"""Matched daily incremental notionals, with independently replayed episode reversions."""
from . import z3_downrisk as main,z3_downrisk_check as check
from .z3_downrisk import *
from .z3_downrisk_audit import part
import csv,io
AUX=ROOT/'z3-downrisk-pairs_20261223'
PAIRS=[('08','08diag'),('10','10pro'),('10wide','10widepro'),('14','14peer'),('14wide','14widepeer')]
def run():
    AUX.mkdir(exist_ok=True)
    protocol=read_json(check.OUT/'protocol.json')
    protocol.update(strategy_id='z3-downrisk-paired',scoring='机制分解；逐日等目标名义的两条实际成交路径配对。只在HYPE入篮后启用。相邻信号间距不超过五个共同收盘合并，直至下一段前计算现金差。按两档成本平均现金差撤销最强正段及最多三段，配对重放，保留期初成交状态。实际成交后名义仍可能不同。不参与重新选优。')
    protocol['data_visibility'].update(code=digest(Path(__file__)),parents={t.OUT.name:z.pool.shared.old.verified(t.OUT) for t in [main,check]})
    jm.write_frozen(AUX/'protocol.json',protocol)
    dates,b=paths();start=dates.index(HYPE);end=len(dates)-1
    results={};ledger={};tasks={};buf=io.StringIO()
    wr=csv.writer(buf);wr.writerow(['版本','同额对照','成本','共同收盘','ETH增量','SOL增量','HYPE增量','同额对照HYPE增量','下期现金差'])
    for study in (main,check):
        w=read_json(study.OUT/'target.json')
        todo=[]
        for kind,ctrl in PAIRS:
            if kind not in study.GROUPS:continue
            k=key(kind);q=key(ctrl)
            results[k]=dict(control=q);ledger[k]={}
            masks=[];diffs={}
            for c in COST:
                def path0(u,tag='postonly'):return read_json(study.path((u,c,tag)))
                x,y=[np.array(w[c][u]) for u in (k,q)]
                np.testing.assert_allclose(abs(x).sum(1),abs(y).sum(1),atol=1e-10,rtol=0)
                mask=np.max(abs(x-y),axis=1)>1e-10
                mask[:start]=False;mask[-1]=False
                masks.append(mask)
                p0,p1=[path0(u)['path'] for u in (k,q)]
                vals,ref=[np.array(t['nav']) for t in [p0,p1]]
                diffs[c]=SIZE*(np.diff(vals)/vals[:-1]-np.diff(ref)/ref[:-1])
                j=results[k][c]=dict(n=int(mask.sum()),cash_diff=float(diffs[c].sum()),gross_delta=float(np.mean(np.array(p0['gross'][start:])-p1['gross'][start:])),
                    fixed_diff=path0(k,'fixed')['stats']['pnl']-path0(q,'fixed')['stats']['pnl'])
                for i in range(start,end):
                    wr.writerow([k,q,c,dates[i],*(x[i,1:4]-b[c][0][i,1:4]),y[i,3]-b[c][0][i,3],diffs[c][i]])
                ledger[k][c]=dict(net=diffs[c][start:].tolist(),ref=ref[start:].tolist())
            ids=np.flatnonzero(masks[0]|masks[1])
            heads=[int(i) for j,i in enumerate(ids) if j==0 or i-ids[j-1]>5]
            groups=list(zip(heads,heads[1:]+[end]))
            score=lambda group:sum(float(diffs[c][slice(*group)].sum()) for c in COST)/len(COST)
            top=sorted([g for g in groups if score(g)>1e-8],key=score,reverse=True)[:3]
            results[k].update(groups=[[dates[i],dates[j],score((i,j))] for i,j in groups],top=top)
            for c in COST:
                for n in [1,3]:
                    todo.append((k,c,'pair'+str(n),[(0,start,REF)]+[(i,j,q) for i,j in top[:n]]))
        study.execute(todo)
        for item in todo:
            k,c,tag,_=item;q=results[k]['control']
            path0=read_json(study.path(item))['path']
            ref=read_json(study.path((q,c,'postonly')))['path']
            results[k][c][tag]=part(path0,dates,start,end)['pnl']-part(ref,dates,start,end)['pnl']
            ledger[k][c][tag]=path0['nav'][start:]
    lines=['# 逐日等目标名义反证','','2025-09-05 至 2026-12-22。后续成交、费用与库存全部重算，均为现金差U。只撤正段，不足三段时不补负段。','','|版本|对照|成本|差异日|事件段|全期差U|入篮后启用|撤最佳后|撤最多三段后|','|---|---|---|---|---|---|---|---|---|']
    for k,t in results.items():
        for c in COST:
            v=t[c]
            lines.append(f"|{k}|{t['control']}|{c}|{v['n']}|{len(t['groups'])}|{v['fixed_diff']:+.2f}|{v['cash_diff']:+.2f}|{v['pair1']:+.2f}|{v['pair3']:+.2f}|")
            print(lines[-1])
    atomic_write(AUX/'paired.csv',buf.getvalue().encode('utf-8-sig'))
    d.save(AUX,protocol,dict(results=results,csv=digest(AUX/'paired.csv')),dict(dates=dates[start:],paths=ledger),lines)
if __name__=='__main__':run()
