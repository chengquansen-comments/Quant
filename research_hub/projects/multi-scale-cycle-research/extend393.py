from extension137 import daily
from opening29 import bars,pd,np,Path,write,json
from update import read,put
from signals21 import hashlib
root=Path("H:/Quant/data/local/soxs_template/reports/v7_20261214_close_inputs/recent_bounded/20261215T010622_586103Z")
def extract():
    manifest=root/"manifest.json"
    a=read(manifest)
    files={}
    refs={"manifest":hashlib.sha256(manifest.read_bytes()).hexdigest(),"collected_at":a["collected_at"]}
    for item in a["responses"]:
        if item["name"] not in ("raw","split","actions"):continue
        p=root/item["path"]
        b=p.read_bytes()
        assert hashlib.sha256(b).hexdigest()==item["sha256"] and item["status"]==200
        refs[item["name"]]=item["sha256"]
        obj=json.loads(b)
        assert obj["next_page_token"] is None
        files[item["name"]]=obj
    actions=files["actions"]["corporate_actions"]
    assert not any(r["symbol"]=="SOXS" for rows in actions.values() for r in rows)
    split=[r for r in actions["forward_splits"] if r["symbol"]=="SOXX"]
    assert len(split)==1 and split[0]["ex_date"]=="2026-11-05"
    def load(name,k):
        t=pd.DataFrame(files[name]["bars"][k])
        t.index=pd.to_datetime(t.t,utc=True).dt.tz_convert("America/New_York").dt.tz_localize(None).dt.normalize()
        assert t.index.is_unique and t.index.is_monotonic_increasing and t.o.between(t.l,t.h).all() and t.c.between(t.l,t.h).all()
        return t[["o","h","c"]].rename(columns=dict(o="open",h="high",c="close"))
    d=load("split","SOXS")
    expected=pd.bdate_range("2026-10-01","2026-12-14").difference(pd.to_datetime(["2026-11-26"]))
    assert d.index.equals(expected) and pd.Timestamp("2026-11-27") in d.index
    older=bars()
    mid,_=daily()
    rows=[]
    for name,t in [("R06",older.loc["2026-10":]),("R136",mid.loc["2026-10":]),("raw",load("raw","SOXS"))]:
        assert t.index.equals(d.index[:len(t)])
        for k in t.columns:
            gap=(t[k]/d.loc[t.index,k]-1).abs()
            rows.append(dict(reference=name,column=k,n=len(t),n_diff=gap.gt(1e-12).sum(),max_bps=gap.max()*1e4))
    checks=pd.DataFrame(rows)
    assert checks.n_diff.sum()==0
    alt=load("raw","SOXX").close/load("split","SOXX").close
    assert np.allclose(alt,np.where(alt.index<"2026-11-05",3.,1.),rtol=1e-4,atol=0)
    if Path("r393/inputs.json").exists():assert read("r393/inputs.json")==refs
    return pd.concat([older,d[d.index>older.index.max()]]),checks,refs
if __name__=="__main__":
    Path("r393").mkdir(exist_ok=True)
    d,a,r=extract()
    write(a,"r393/matching.csv")
    put("r393/inputs.json",r)
    d.to_csv(".local/r393.csv",index_label="day")
    print(a.to_string(index=False),len(d),d.index[-1])
