from morning101 import inputs,pd,np,fit,Path,write,B
from premarket99 import ROOT
from opening29 import bars
from screen import prices,panel
from update import put,read
import hashlib,json

ARCH=Path("H:/Quant/data/local/soxs_template/smh_perp_inputs/cohort_bn_refresh_20261114T091722_841998Z/recent_bounded/20261114T091724_088175Z")
def daily():
    m=json.loads((ARCH/"manifest.json").read_bytes())
    entry=next(r for r in m["responses"] if r["name"]=="split")
    body=(ARCH/entry["path"]).read_bytes()
    assert hashlib.sha256(body).hexdigest()==entry["sha256"] and entry["status"]==200
    response=json.loads(body)
    assert response["next_page_token"] is None
    a=pd.DataFrame(response["bars"]["SOXS"])
    a.index=pd.to_datetime(a.t,utc=True).dt.tz_convert("America/New_York").dt.tz_localize(None).dt.normalize()
    assert a.index.is_unique and a.index.is_monotonic_increasing
    assert a.c.between(a.l,a.h).all() and a.o.between(a.l,a.h).all()
    a=a[["o","h","c"]].rename(columns=dict(o="open",h="high",c="close"))
    old=bars()
    common=a.index.intersection(old.index)
    assert common.equals(old.loc["2026-10":].index)
    diff=(old.loc[common]-a.loc[common]).abs()
    gap=a.index[-1]
    combined=pd.concat([old,a[a.index>old.index.max()]]).sort_index()
    missing=pd.bdate_range(old.index.max(),gap).difference(combined.index)
    assert missing.empty
    return combined,dict(source=entry["sha256"],overlap=len(common),max_diff=diff.max().to_dict(),
        different=diff.gt(1e-8).sum().to_dict(),new_sessions=len(a)-len(common),last=str(gap.date()))
def pre():
    m=(ROOT/"manifest.json").read_bytes()
    assert hashlib.sha256(m).hexdigest()==read("r66/checks.json")["manifest"]
    items=[]
    for rec in json.loads(m)["pages"]:
        b=(ROOT/rec["path"]).read_bytes()
        assert hashlib.sha256(b).hexdigest()==rec["sha256"]
        items.extend(json.loads(b)["bars"]["SOXS"])
    p=pd.DataFrame(items).drop_duplicates()
    t=pd.to_datetime(p.t,utc=True).dt.tz_convert("America/New_York")
    p.index=t.dt.tz_localize(None).dt.normalize()
    g=p[t.dt.hour.eq(9).to_numpy()&t.dt.minute.eq(0).to_numpy()]
    assert g.index.is_unique
    return g[g.n.gt(0)&g.c.between(g.l,g.h)].c
def extension():
    tr=inputs().dropna(subset=B+["g","risk","end_risk","activity","range_day","x"])
    tr=tr[tr.end_risk<"2026-10-01"]
    d,info=daily()
    a=pre()
    prices["new_inv"]=1/d.close
    f=panel("new_inv",d.close)[0][B].shift()
    f["g"]=np.log(a/d.close.shift())
    cost=(d.close.shift()*d.index.to_series().diff().dt.days*.05/365).fillna(0).cumsum()
    u=(d.high*1.00036+cost).rolling(5).max().shift(-4)
    f["y"]=((u-cost.shift())>=d.close.shift()*1.15).astype(float).where(u.notna())
    f=f.loc["2026-10":].dropna()
    z=f[["y"]].copy()
    for k,c in [("U",[]),("gap",["g"]),("B",B),("BG",B+["g"]),("Down",["down"]),("DG",["down","g"])]:
        z[k]=fit(tr[c].values,tr.risk.values,f[c].values)
    old=pd.read_csv(".local/r102.csv",index_col="day",parse_dates=["day"]).loc["2026-10":]
    assert old.index.equals(z.loc[:"2026-10-15"].index) and old.y.equals(z.y.loc[old.index])
    err=float((z.loc[old.index]-old[z.columns]).abs().max().max())
    assert err<1e-10 and old.n_train.eq(len(tr)).all()
    info.update(last_training_label=str(tr.end_risk.max().date()),n_train=len(tr),max_error=err,old_origins=len(old),
        last_premarket=str(a.index.max().date()),new_origins=len(z)-len(old))
    print(info)
    put("r136/checks.json",info)
    return z
if __name__=="__main__":
    for k in ["r136","r137"]:
        Path(k).mkdir(exist_ok=True)
    z=extension()
    z.to_csv(".local/r137.csv",lineterminator="\n")
    rows=[]
    for label,g in [("old",z.loc[:"2026-10-15"]),("new",z.loc["2026-10-16":])]:
        a=g.drop(columns="y").sub(g.y,axis=0).pow(2)
        for k in a.columns:
            r=dict(window=label,model=k,n=len(g),events=int(g.y.sum()),first=str(g.index[0].date()),last=str(g.index[-1].date()),
                rate=g.y.mean(),mean=g[k].mean(),bias=(g.y-g[k]).mean(),brier=a[k].mean())
            if k in ("DG","BG"):
                b="Down" if k=="DG" else "B"
                omit=1-(a[k].sum()-a[k])/(a[b].sum()-a[b])
                r.update(gain=1-a[k].mean()/a[b].mean(),min_omit=omit.min(),max_omit=omit.max())
            rows.append(r)
    out=pd.DataFrame(rows)
    write(out,"r137/extension.csv")
    print(out[out.window=="new"].to_string(index=False))
