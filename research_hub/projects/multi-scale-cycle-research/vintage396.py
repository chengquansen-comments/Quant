from extend393 import root,extract,read,hashlib,json,pd,np,Path,write
from opening29 import touch
def vintages():
    ds=[]
    path=Path("r396/archives.csv")
    if path.exists():
        files=[root.parents[2]/f for f in pd.read_csv(path).manifest]
    else:
        files=sorted(root.parents[2].glob("v7_2026*_close_inputs/recent_bounded/*/manifest.json"))
    assert len(files)==12
    for f in files:
        m=read(f)
        row=dict(manifest=f.relative_to(root.parents[2]).as_posix(),sha=hashlib.sha256(f.read_bytes()).hexdigest(),
            collected=m["collected_at"],end=m["end"])
        assets={}
        for r in m["responses"]:
            if r["name"] not in ["raw","split"]:continue
            p=f.parent/r["path"]
            assert r["status"]==200 and hashlib.sha256(p.read_bytes()).hexdigest()==r["sha256"]
            row[r["name"]]=r["sha256"]
            o=read(p)
            assert o["next_page_token"] is None
            for k in ["SOXS","SOXX","SMH"]:
                t=pd.DataFrame(o["bars"][k])
                t.index=pd.to_datetime(t.t,utc=True).dt.tz_convert("America/New_York").dt.tz_localize(None).dt.normalize()
                assert t.index.is_unique and t.index.is_monotonic_increasing
                assert t.o.between(t.l,t.h).all() and t.c.between(t.l,t.h).all()
                assets[k if r["name"]=="split" else k+"_raw"]=t[["o","h","l","c"]].rename(columns=dict(o="open",h="high",l="low",c="close"))
        a=assets["SOXS"]
        assert str(a.index[-1].date())==row["end"]
        assert pd.Timestamp(m["collected_at"]).tz_convert("America/New_York").tz_localize(None)>=a.index[-1]+pd.Timedelta(hours=16)
        row.update(n=len(a),raw_split_diff=(a!=assets["SOXS_raw"]).sum().sum())
        ds.append((row,assets))
    table=pd.DataFrame([r for r,_ in ds])
    if path.exists():assert table.sha.tolist()==pd.read_csv(path).sha.tolist()
    write(table,path)
    return ds
def scores(d,base):
    a=base["SOXS"]
    ref=touch(a,.05)
    ref=ref.loc["2026-10-15":]
    results=[]
    used=set()
    for row,items in d:
        x=items["SOXS"]
        assert x.index.equals(a.loc[:row["end"]].index)
        t=touch(x,.05)
        new=[j for j in ref.index if j not in used and j in t.index]
        used.update(new)
        delta=(x/a.loc[x.index]-1).abs()
        out=dict(end=row["end"],n=len(x),new=len(new),changes=(delta>1e-12).sum().sum(),peak_bps=delta.max().max()*1e4,
            touch_mismatch=(t.loc[new,"first"].gt(0)!=ref.loc[new,"first"].gt(0)).sum(),
            timing_mismatch=t.loc[new,"first"].ne(ref.loc[new,"first"]).sum())
        results.append(out)
    assert len(used)==37
    return pd.DataFrame(results)
if __name__=="__main__":
    Path("r396").mkdir(exist_ok=True)
    d=vintages()
    latest=d[-1][1]
    x=latest["SOXS"]
    y=extract()[0]
    assert (x[y.columns]/y.loc[x.index]-1).abs().max().max()<1e-12
    result=scores(d,latest)
    write(result,"r396/comparison.csv")
    rows=[]
    for day,ref in [("2026-11-20",[67.06,84.86,67.05,83.16]),("2026-11-23",[45.05,56.30,45.00,49.11])]:
        for field,v in zip(x.columns,ref):rows.append(dict(day=day,field=field,delta_usd=x.at[pd.Timestamp(day),field]-v))
    write(pd.DataFrame(rows),"r396/external.csv")
    print(result.to_string(index=False))
    print("peak external cents",100*max(abs(r["delta_usd"]) for r in rows))
