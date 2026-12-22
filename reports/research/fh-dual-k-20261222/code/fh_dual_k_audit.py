"""Read-only reconstruction and paired robustness checks for FH-DUAL-K."""
from collections import Counter
from pathlib import Path
import json

import numpy as np

from tools.market.jm8_v11 import write_frozen
from tools.soxs_template import fh_dual_k_run as run
from tools.soxs_template import z2_robustness as gate
from tools.soxs_template import z6_b131_gates as soxs_family
from tools.soxs_template import z7_timing_audit_r1 as gold_family

ROOT=run.ROOT.with_name("fh-dual-k-audit-r1_20261222")
COSTS=gate.COSTS
FAMILIES=[["S4","S117"],["G","F"],["G_book","F_book"]]


def load(book,cost,window="test"):
    with np.load(run.ROOT/f"{book}_{cost}_{window}.npz") as f:
        x=f["data"]
    assert np.isfinite(x).all() and x[:,:,0].min()>0
    return {k:x[:,i] for i,k in enumerate(run.family(book))}


def daily(nav):
    return np.diff(nav,axis=0)/nav[:-1]


def archive_book():
    a=gold_family
    keys=list(a.read_json(a.panel/"results.json")["results"]["prior"])
    keys+=a.previous.choices+[a.fix.code(k) for k in a.previous.spec]+a.prev.keys+a.old.names+a.choices
    ret={}
    for cost in COSTS:
        with np.load(a.panel/"core.npz") as z:
            old=z[cost+"prior"]
        def data(folder):
            with np.load(folder/(cost+".npz")) as f:
                return f["data"][:,:,0]
        left=data(a.previous.first.root)
        right=data(a.previous.root2)
        runs=dict(zip([a.core,*a.previous.first.pairs],left.T))|dict(zip(a.previous.spec,right.T))
        with np.load(a.fix.corrected/(cost+".npz")) as f:
            fixed=f["nav"]
        paths=np.column_stack([*[runs[k] for k in a.previous.choices],fixed,
                               data(a.prev.root)[:,1:],data(a.old.root)[:,len(a.old.refs):],
                               data(a.root)[:,len(a.refs):]])
        ret[cost]=np.column_stack([old,daily(paths)[a.u.FIRST:]])
        assert ret[cost].shape[1]==len(keys)
    return ret,keys


def archive_cash():
    m=run.metals
    n=len(m.ds)
    paths={}
    for c in COSTS:
        d=m.prev.solo_ctx["sip",c]
        ctx=run.SimpleNamespace(ds=m.ds,nav=d.nav[-n:],calendar=d.calendar[-n:],ix=list(range(n)),
                                fee=d.fee,op=d.op[-n:],close=d.close[-n:],gross=d.gross[-n:],
                                stress=d.stress[-n:],room=d.room[-n:])
        def again(k):
            return m.model.blend(ctx,m.source(k,"sip",True)[-n:],1.,solo=True)["nav"]
        paths[c]=daily(np.column_stack([again(k) for k in m.names]))
    return paths,m.names


def selection(group,paths):
    old,keys=soxs_family.prior_matrices() if group[0]=="S4" else archive_cash() if group[0]=="G" else archive_book()
    labels=[run.label(b,k) for b in group for k in run.family(b)]
    new={c:daily(np.column_stack([paths[b,c][k][:,0] for b in group for k in run.family(b)])) for c in COSTS}
    tail=len(old["main"])
    joined={c:np.column_stack((old[c],new[c][-tail:])) for c in COSTS}
    joint_names=keys+labels
    unique,unique_names=soxs_family.prev.memory.unique(joined,joint_names)
    out={"local_n":len(labels),"old_n":len(keys),"available_n":len(unique_names),"length":tail}
    for label,matrix,names in (("local",new,labels),("prior",unique,unique_names)):
        out[label]={str(n):gate.audit.pbo(matrix,n,names) for n in (6,8)}
        print("PBO",group,label,len(names),[out[label][k]["pbo"] for k in ("6","8")],flush=True)
    for b in group:
        j=labels.index(run.label(b,"dual"))
        candidates=[i for i in range(len(unique_names))
                    if all(np.array_equal(new[c][-tail:,j],unique[c][:,i]) for c in COSTS)]
        assert len(candidates)==1
        out[b]={c:dict(local=gate.dsr(new[c],j,len(labels)),
                       cumulative=gate.dsr(unique[c],candidates[0],len(joint_names))) for c in COSTS}
    return out


def checksums(book,cost,arm,days,values):
    records=[r for r in run.short.read(run.ROOT/f"{book}_{cost}_ledger.csv") if r["arm"]==arm]
    assert len(records)==len(days)-1
    nav=values[:,0]
    if book.startswith("S"):
        delta=np.array([float(r["price_pnl"])-float(r["fee"])-float(r["borrow"])+float(r["fund"]) for r in records])
        error=max(abs(daily(nav)-delta))
        counter={side:dict(signals=sum(1 for r in records if r["direction"]==s and abs(float(r["delta"]))>1e-12),
                           order_changes=sum(1 for r in records if r["direction"]==s and abs(float(r["order_effect"]))>1e-10))
                 for s,side in [("1","up"),("-1","down")]}
        terminal=np.prod(1+delta)
        share_error=[]
        qty=float(records[0]["held"])-float(records[0]["trade"])
        for row in records:
            qty+=float(row["trade"])
            share_error.append(abs(float(row["held"])-qty))
        assert max(share_error)<1e-9
        initial=1.
    else:
        initial=100000.
        net=np.array([float(r["metal"])+float(r["core"]) for r in records])
        error=max(abs(net-np.diff(nav))/nav[:-1])
        terminal=initial+net.sum()
        counter={}
        for sym in ("GLD","SLV"):
            units=0.
            for row in records:
                units+=float(row[sym+"_filled"])
                assert abs(units-float(row[sym+"_qty"]))<1e-7
        assert all(float(row["target"])<=float(row["cap"])+1e-10 for row in records)
    assert nav[0]==initial and error<1e-9
    np.testing.assert_allclose(terminal,nav[-1],rtol=1e-9)
    assert all(row["signal"]==days[i] and row.get("execution",row.get("day"))==days[i+1] for i,row in enumerate(records))
    return dict(ledger_rows=len(records),max_daily_error=error,terminal_relative_error=abs(terminal/nav[-1]-1),actions=counter)


def match(book,cost,signals,paths):
    base=paths["parent"]; dual=paths["dual"]
    exposure=lambda v:float(np.mean(v[:-1,2]))
    target=min(exposure(base),exposure(dual))
    output={"target":target}
    for name,curve in [("dual",dual),("parent",base)]:
        level=1.
        best=(abs(exposure(curve)/target-1),1.,curve[:,0])
        for _ in range(8):
            if best[0]<1e-5:
                break
            level*=target/max(exposure(curve),1e-12)
            y=run.replay(book,name,cost,signals,level=min(1.,level))
            curve=np.column_stack([y["nav"],y["turn"],y["exposure"]])
            error=abs(exposure(curve)/target-1)
            if error<best[0]:
                best=error,min(1.,level),curve[:,0]
        output[name]=dict(error=best[0],level=best[1],**gate.engine.nav_stats(best[2],run.metals.ds))
    return output


def reference(cost):
    m=run.metals
    dates=m.ds
    out={}
    for key in (run.short.global4,run.short.ten,run.short.dynamic,run.short.v7):
        for w in ("test","all"):
            value=run.short.path(cost,key,w)
            out[key+"/"+w]=gate.engine.nav_stats(value[:,0],run.short.pack(cost,w,"S")[0],value[:,2],value[:,1])
    for key in [m.severe,m.v31,m.defense]:
        cash=m.first.sleeve(cost,key)[0]
        out[key+"/all"]=gate.engine.nav_stats(cash[:,0],m.prev.solo_dates)
    for key in (m.core,m.defid,run.FLOW,m.spread):
        sim=m.simulate(cost,key)
        out[key+"/book"]=run.metrics(sim,dates)
    return out


def compare(book,signals,paths,metrics,selection_info):
    days=run.metals.ds
    results={}
    primary="dual"
    def win(c,k):
        return metrics[book,c,"normal",k]["calmar"]>metrics[book,c,"normal","parent"]["calmar"]+1e-10
    phases=run.metals.first.spans
    best=set()
    for c in COSTS:
        a=paths[book,c]
        y,b=a[primary][:,0],a["parent"][:,0]
        lift=np.log(y/b)
        event={days[i]:float(lift[j]-lift[i]) if abs(lift[j]-lift[i])>1e-11 else 0. for i,j in phases}
        con=gate.concentration(event)
        if con["best"]:
            best.add(con["best"])
        windows={f"{w}-{side}":gate.windows(days,y,b,w,side=="tail")
                 for w in [126,252] for side in ("head","tail")}
        match_result=match(book,c,signals,a)
        tests={arm:checksums(book,c,arm,days,a[arm]) for arm in ("parent","dual")}
        def difference(arm):
            return np.log(a[arm][-1,0]/b[-1])
        up,down,pair=[difference(arm) for arm in ["up_only","down_only","dual"]]
        attribution=dict(up_alone=up,down_alone=down,net=pair,interaction=pair-up-down,
                         up_contribution=(pair+up-down)/2,down_contribution=(pair+down-up)/2)
        assert abs(attribution["up_contribution"]+attribution["down_contribution"]-pair)<1e-12
        if not book.startswith("S"):
            gold,ratio=difference("stock_only"),difference("ratio_only")
            attribution.update(metal_level=gold,spread=ratio,level_spread_interaction=pair-gold-ratio)
        omit={}
        for i,j in phases:
            counter=run.replay(book,primary,c,signals,omit=(i,j))
            score=gate.engine.nav_stats(counter["nav"],days)
            omit[days[i]]=dict(calmar=score["calmar"],cagr=score["cagr"],drawdown=score["drawdown"],
                               relative=counter["nav"][-1]/b[-1]-1)
        trade_bounds=metrics[book,c,"normal",primary]
        ref=metrics[book,c,"normal","parent"]
        limit=(trade_bounds["cagr"]>=ref["cagr"]-1e-10 and trade_bounds["drawdown"]<=ref["drawdown"]+1e-10
               and (not book.startswith("S") or trade_bounds["annual_turnover"]<=20))
        delay=metrics[book,c,"delay",primary]["calmar"]>metrics[book,c,"delay","parent"]["calmar"]+1e-10
        out_walk={}
        for name in ("dual","expanding","rolling504"):
            nav=a[name][:,0]
            out_walk[name]=[dict(start=days[left],end=days[right],net_log=float(np.log(nav[right]/nav[left])-np.log(b[right]/b[left])))
                            for left,right in ((i,min(i+126,len(days)-1)) for i in range(0,len(days)-1,126))]
        results[c]=dict(full=win(c,primary),exposure_match=match_result,delay=delay,limits=limit,
                        checks=tests,windows=windows,event_values=event,concentration=con,
                        omitted=omit,attribution=attribution,chronological=out_walk,dsr=selection_info[book][c])
    matched=None
    if all(results[c]["exposure_match"][arm]["error"]<=.005 for arm in ("parent","dual") for c in COSTS):
        matched=all(results[c]["exposure_match"]["dual"]["calmar"]>results[c]["exposure_match"]["parent"]["calmar"]+1e-10 for c in COSTS)
    omission={c:{d:results[c]["omitted"][d]["calmar"]>metrics[book,c,"normal","parent"]["calmar"]+1e-10 and
                    results[c]["omitted"][d]["relative"]>1e-10 for d in best} for c in COSTS}
    neighbors={key:all(win(c,key) for c in COSTS) for key in run.model.NEIGHBORS}
    pbo=max(selection_info[key][n]["pbo"] for key in ("local","prior") for n in ("6","8"))
    verdict=gate.decide({c:results[c]["windows"] for c in COSTS},
                        {c:results[c]["dsr"]["cumulative"] for c in COSTS},
                        pbo,list(neighbors.values()),matched,all(results[c]["delay"] for c in COSTS),
                        all(results[c]["full"] for c in COSTS),complete=False,
                        independent_events={c:results[c]["event_values"] for c in COSTS},
                        omissions=omission,walk_forward=all(win(c,v) for c in COSTS for v in ("expanding","rolling504")),
                        forward=None,original_limits=all(results[c]["limits"] for c in COSTS))
    return dict(by_cost=results,primary=verdict,neighbors=neighbors,omit_pass=omission,
                pbo_diagnostic=pbo,trial_history_complete=False)


def run_audit():
    ROOT.mkdir(exist_ok=True)
    with run.catalog.catalog_lock(ROOT):
        books=run.sources()
        data=run.compute_signals(books)
        old=[run.ROOT,soxs_family.root,soxs_family.report,gold_family.fix.corrected,
             gold_family.root,gold_family.old.root,gold_family.prev.root]
        protocol=dict(strategy_id="FH-DUAL-K-AUDIT",strategy_version=run.VERSION,
            baseline=run.PARENTS,variants=run.BOOKS,code_sha256=run.parent.sha(Path(__file__)),
            windows=[run.START,run.END],costs=run.parent.COSTS,
            parameters=dict(events=run.metals.first.spans,gates=gate.LIMITS,
                controls="Predeclared dual, no selection. Pair parent and candidate for one extra day, matched lower mean exposure .5% tolerance, all 13 K-removal replays, all 126/252 head and tail windows, 4 neighbors.",
                overlap="Prior leg inventories on pre-specified calendar blocks, independence not established. Same-date returns for PBO; six/eight, more conservative; exact duplicates removed in recovered family. DSR uses all available columns before de-duplication.",
                further="Time-ordered online model, plus 504 and expanding, no tuning; issue 126-day diagnostic fold logs. No prospective evidence or claim of complete selection history."),
            scoring="Revenue, risk, incremental utility and robustness reported separately. Keep actual failures.",
            data_visibility={d.name:run.parent.verify(d) for d in old})
        write_frozen(ROOT/"protocol.json",run.clean(protocol))
        if (ROOT/"results.json").exists():
            print("verified",run.parent.verify(ROOT))
            return
        rows=run.short.read(run.ROOT/"metrics.csv")
        metric={(r["book"],r["cost"],r["mode"],r["arm"]):{k:float(r[k]) for k in ["calmar","cagr","drawdown","annual_turnover"]}
                for r in rows if r["window"]=="test"}
        paths={(b,c):load(b,c) for b in run.BOOKS for c in COSTS}
        results=dict(benchmarks={c:reference(c) for c in COSTS},families={},tests={})
        for group in FAMILIES:
            sel=selection(group,paths)
            results["families"][group[0]]=sel
            for b in group:
                results["tests"][b]=compare(b,data,paths,metric,sel)
                print(b,results["tests"][b]["primary"],flush=True)
        run.short.finish(ROOT,run.clean(results),code=run.parent.sha(Path(__file__)))
        print("verified",run.parent.verify(ROOT))


if __name__=="__main__":
    run_audit()
