from paper333 import collect,revisions,keys,pd,np,Path,write,hashlib
from get333 import urllib,time,ThreadPoolExecutor
import sys
cache=Path(".local/cp336")
def schedule(pages):
    t=revisions(pages)
    return sorted(set(pd.Period(p,freq="Q") for p in t.loc[t.changed>0,"period"]))
def url(q,k):
    t=q.end_time.normalize()
    return f"https://alfred.stlouisfed.org/graph/alfredgraph.csv?id={k}&vintage_date={(q+1).end_time.date()}&cosd={(t-pd.Timedelta(days=126)).date()}&coed={t.date()}"
def path(q,k):return cache/f"{q}-{k}.csv"
def get(pair):
    q,k=pair
    p=path(q,k)
    if p.exists():return True
    try:
        with urllib.request.urlopen(url(q,k),timeout=20) as r:b=r.read(100000)
        assert b.startswith(b"observation_date,")
        p.write_bytes(b)
        time.sleep(.4)
        return True
    except Exception as e:
        print(q,k,str(e)[:80],flush=True)
        return False
def evaluate(pages,qs):
    prior=pd.read_csv(".local/r334.csv",index_col=0,parse_dates=["latest","previous"])
    rows=[]
    hashes=[]
    for q in qs:
        key=str(q)
        row=dict(quarter=key,status="not_eligible")
        rows.append(row)
        if prior.loc[key,"status"]!="matched":continue
        x=prior.loc[key]
        dates=[x.previous,x.latest]
        v={}
        for k in keys:
            p=path(q,k)
            entry=dict(quarter=key,series=k,vintage=(q+1).end_time.date(),status="missing")
            hashes.append(entry)
            if not p.exists():continue
            entry["sha256"]=hashlib.sha256(p.read_bytes()).hexdigest()
            f=pd.read_csv(p,index_col=0,parse_dates=[0])
            entry["header"]=f.columns[0]
            if f.columns[0]!=k+"_"+(q+1).end_time.strftime("%Y%m%d"):
                entry["status"]="wrong_vintage"
                continue
            if not f.index.is_unique or not f.index.is_monotonic_increasing or not f.iloc[:,0].reindex(dates).gt(0).all():
                entry["status"]="absent_endpoints"
                continue
            s=f.iloc[:,0]
            t=pages.get((q+1,k))
            if t is not None:
                overlap=s.dropna().index.intersection(t.index)
                assert s.loc[overlap].equals(t.loc[overlap])
            v[k]=s.loc[dates]
            entry["status"]="OK"
        if len(v)!=3:
            row["status"]="incomplete"
            continue
        a=pd.DataFrame({k:pages[q,k].loc[dates] for k in keys})
        b=pd.DataFrame(v)
        def ratios(x):return np.log(x.ABCOMPN/x.COMPAPER).values
        l,r=ratios(a),ratios(b)
        old=l[1]-l[0]
        new=r[1]-r[0]
        start=l[0]-r[0]
        end=r[1]-l[1]
        assert abs(x.shock-old)<1e-12 and abs(new-old-start-end)<1e-12
        row.update(status="OK",original=old,later=new,revise_first=old+start,revise_last=old+end,delta_bp=(new-old)*1e4,
            reversed=old*new<0,only_end_reversed=old*(old+end)<0)
    Path("r336").mkdir(exist_ok=True)
    write(pd.DataFrame(hashes),"r336/audit.csv")
    z=pd.DataFrame(rows)
    write(z,"r336/revisions.csv")
    print(z.round(6).to_string(index=False))
if __name__=="__main__":
    pages=collect()[1]
    qs=schedule(pages)
    if "--fetch" in sys.argv:
        cache.mkdir(exist_ok=True)
        with ThreadPoolExecutor(2) as pool:ok=list(pool.map(get,[(q,k) for q in qs for k in keys]))
        print(sum(ok),len(ok))
    else:evaluate(pages,qs)
