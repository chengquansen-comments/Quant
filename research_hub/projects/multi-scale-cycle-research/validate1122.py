"""MACRO-SPOT-RISK 1.1. Validation of the seven registered L1 cases only."""
from validate981 import check
from score1121 import pd,np,out,variables,keys,extract,diagnostics
from update import put
cases=[("JOBS","BTCUSDT",30),("JOBS","ETHUSDT",30),("JOBS","ETHUSDT",60),
      ("JOBS","ETH_BTC",30),("JOBS","ETH_BTC",60),("JOBS","ETH_BTC",360),("US_CPI","ETH_BTC",60)]
def run():
    d=pd.read_csv("r1118/paths.csv.gz")
    prior=pd.read_csv("r1119/scores.csv").query("pass_screen")
    assert len(prior)==len(cases)
    for k in ["origin","end","mature","last","date"]:d[k]=pd.to_datetime(d[k],utc=True,format="mixed")
    records=[];tests=[];details=[]
    for event,asset,minutes in cases:
        g=extract(d[(d.clock=="am")&(d.asset==asset)&(d.minutes==minutes)],event)
        g["event"]=event
        meta=dict(event=event,asset=asset,minutes=minutes)
        v=g[g[event]==1]
        z=v[v["mode"]=="base"];late=v[v["mode"]=="delay"]
        records.append(v[["event","asset","minutes","mode","origin","end","mature","last","n_train","truth"]+variables])
        r,enough,stable=diagnostics(z,late)
        previous=prior[(prior.event==event)&(prior.asset==asset)&(prior.minutes==minutes)].iloc[0]
        assert len(z)==previous.n and enough and stable
        for b in ["S","C"]:
            assert abs(r[b+"_gain"]-previous[b+"_gain"])<1e-8
            assert previous[b+"_all"]>0
        loss=z[variables].sub(z.truth,axis=0).pow(2)
        latest=z[z.origin.dt.year>=2023]
        recent=latest[variables].sub(latest.truth,axis=0).abs()
        last_scores=recent.pow(2).mean();last_abs=recent.mean()
        verified=True;valid=True;local=[]
        for name in ["S","C"]:
            for ref in [name,"U","hold"]:
                diff=(loss[ref]-loss[name+"x"]).to_numpy()
                valid &= bool(last_scores[name+"x"]<last_scores[ref] and last_abs[name+"x"]<last_abs[ref])
                for L in [3,6]:
                    p=check(diff,L)
                    adj=min(1.,900*p)
                    local.append(adj);verified &= adj<=.05
                    tests.append(dict(**meta,model=name+"x",control=ref,L=L,p=p,adjusted=adj))
        details.append(dict(**meta,n=len(z),delay_n=len(late),recent=len(recent),recent_pass=valid,
              original=loss.mean().to_dict(),S_gain=r["S_gain"],C_gain=r["C_gain"],
              recent_mse=last_scores.to_dict(),recent_mae=last_abs.to_dict(),min_adj=min(local),max_adj=max(local),
              status="CONFIRMED" if verified and valid else "REJECTED"))
        print(event,asset,minutes,valid,min(local),max(local))
    f=pd.concat(records,ignore_index=True)
    out(f,"r1122/primary.csv")
    put("r1122/results.json",dict(n=len(f),draws=499999,family=900,groups=details,tests=tests))
if __name__=="__main__":run()
