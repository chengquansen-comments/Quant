from get260 import years,folder,link,Path,json
import hashlib
from signals21 import pd,np,write,prices
from update import read,put
from pairs242 import calendar
from credit187 import history
def awards():
    data=[]
    hashes={}
    for y in years:
        b=(folder/f"{y}.json").read_bytes()
        v=json.loads(b)
        assert all(f"{y}-01-01"<=r["auction_date"]<=min("2026-10-21",f"{y+1}-12-31") for r in v)
        hashes[y]=dict(url=link(y),rows=len(v),sha256=hashlib.sha256(b).hexdigest())
        data.extend(v)
    path=Path("r260/inputs.json")
    if path.exists():assert read(path)=={str(k):v for k,v in hashes.items()}
    else:put(path,hashes)
    a=pd.DataFrame(data).replace("null",pd.NA)
    t=a[a.security_type.isin(["Note","Bond"])&a.floating_rate.eq("No")&a.inflation_index_security.eq("No")].copy()
    assert t.original_security_term.isin([str(k)+"-Year" for k in [2,3,5,7,10,20,30]]).all()
    assert not t.duplicated(["auction_date","cusip"]).any()
    for c in ("auction_date","issue_date","record_date","announcemt_date"):
        t[c]=pd.to_datetime(t[c])
        assert t[c].notna().all()
    assert (t.announcemt_date<=t.auction_date).all() and (t.auction_date<=t.issue_date).all()
    t["latest"]=t[["auction_date","issue_date","record_date"]].max(axis=1)
    fields=["direct_bidder_accepted","indirect_bidder_accepted","primary_dealer_accepted","comp_accepted","bid_to_cover_ratio"]
    for c in fields:t[c]=pd.to_numeric(t[c]).astype(float)
    t["complete"]=t[fields].notna().all(axis=1)
    parts=t[fields[:3]].sum(axis=1)
    assert parts[t.complete].eq(t.loc[t.complete,"comp_accepted"]).all()
    t["share"]=t.primary_dealer_accepted/t.comp_accepted
    t["log_cover"]=np.log(t.bid_to_cover_ratio)
    t["current_term"]=t.security_term.where(t.security_term.str.endswith("-Year"),t.original_security_term)
    assert t[t.complete].share.between(0,1).all()
    return t.sort_values(["auction_date","cusip"])
def inputs(term="original_security_term",ordinary=False):
    t=awards()
    if ordinary:t=t[~t.announcemt_date.eq(t.auction_date)]
    ix0,ix=calendar()
    dates=ix0.index.append(ix.index)
    t=t[t.complete].copy()
    j=dates.searchsorted(t.latest,side="right")+2
    t=t[j<len(dates)].copy()
    t["day"]=dates[j[j<len(dates)]]
    assert (t.day>t.latest).all()
    rows=[]
    for key,a in t.groupby(term):
        a=a.sort_values(["day","auction_date","cusip"])
        for day,g in a.groupby("day"):
            prev=a[a.day<day].tail(12)
            if len(prev)<12:continue
            for v in g.itertuples():
                rows.append(dict(day=day,cusip=v.cusip,auction=v.auction_date,source=v.latest,term=key,
                    award=v.share-prev.share.median(),cover=v.log_cover-prev.log_cover.median(),
                    weight=v.comp_accepted,prior_last=prev.day.max()))
    z=pd.DataFrame(rows).sort_values(["day","cusip"])
    a=z.groupby("day").agg(n=("cusip","size"),auctions=("auction","nunique"),weight=("weight","sum"))
    for name in ["award","cover"]:
        a[name]=(z[name]*z.weight).groupby(z.day).sum()/a.weight
    b=history()[["DGS2","DGS10"]].reindex(dates,method="ffill").ffill(limit=3).diff(21).shift(2)
    return z,a.join(b)
if __name__=="__main__":
    Path("r260").mkdir(exist_ok=True)
    t=awards()
    t["changed"]=t.current_term.ne(t.original_security_term)
    v=t.groupby([t.auction_date.dt.year,"original_security_term"]).agg(n=("cusip","size"),complete=("complete","sum"),
        changed=("changed","sum"),median=("share","median")).reset_index()
    write(v,"r260/coverage.csv")
    write(t[t.changed|~t.complete|t.announcemt_date.eq(t.auction_date)][["auction_date","cusip","original_security_term","security_term","issue_date","complete"]],"r260/exceptions.csv")
    print(len(t),t.complete.sum(),t.changed.sum(),t.closing_time_comp.value_counts(),t.record_date.ne(t.issue_date).sum())
    z,a=inputs()
    print(len(z),a.shape,a.index.min(),a.index.max(),a["n"].value_counts())
