from lineage170 import labels,read,prices,pd,np,Path,write,git
from update import put
def collect(r):
    n=int(r["path"].split("/")[0][1:])
    if n<=168:
        return labels(r)
    assert n in (180,202)
    key=r["asset"]
    suffix="" if n==180 else "-"+key
    v=pd.read_csv(f".local/r{n}{suffix}.csv",index_col=0,parse_dates=[0])
    assert len(v)==r["n"]
    if n==180:
        ix=prices["SOXS"].index
        t=ix.get_indexer(v.index)
        assert min(t)>0
        anchor=ix[t-1]
        end=v.index
        task="first_day"
    else:
        anchor=v.index
        end=pd.DatetimeIndex(v.end)
        assert end.equals(anchor+pd.Timedelta(days=1))
        task="log_intraday_rv"
    return pd.DataFrame(dict(id=r["id"],asset=key,anchor=anchor,end=end,task=task,y=v.y.values,
        venue="primary" if n==180 else "mark",clock=v.index))

def lineage(rows):
    files={}
    for r in rows:
        k=r["path"].split("/")[0]
        n=int(k[1:])
        names=[f"freeze{n:02}.md",r["path"],k+("/self_review.json" if n<=10 else "/independent.json")]
        for name in names:
            if name not in files:
                commits=git("log","--first-parent","--format=%H","--",name).decode().splitlines()
                assert commits
                files[name]=(commits[-1],commits[0])
        f=files[names[0]][0]
        first,last=files[names[1]]
        peer=files[names[2]][1]
        assert git("merge-base",f,first).decode().strip()==f and f!=first
        assert git("merge-base",f,peer).decode().strip()==f and f!=peer
        assert git("show",f+":./"+names[0]).replace(b"\r\n",b"\n")==Path(names[0]).read_bytes().replace(b"\r\n",b"\n")
        yield dict(id=r["id"],decision=r["outcome"],round=n,freeze=f,initial=first,effective=last,review=peer,n=r["n"])

def main():
    Path("r205").mkdir(exist_ok=True)
    universe=[r for r in read("ledger.json") if int(r["path"].split("/")[0][1:])<=204]
    stages=pd.DataFrame(universe)
    table=stages.groupby(["stage","outcome"]).size().reset_index(name="entries")
    print(table.to_string(index=False))
    write(table,"r205/stages.csv")
    records=[r for r in universe if r["stage"]=="L2"]
    a=pd.concat([collect(r) for r in records],ignore_index=True)
    keys=["asset","task","anchor","end"]
    strict=keys+["venue"]
    v=a.groupby(strict).y
    assert (v.max()-v.min()).abs().max()<1e-9
    hist=pd.DataFrame(lineage(records))
    write(hist,"r205/commits.csv")
    overview=dict(labels=len(a),with_venue=len(a.drop_duplicates(strict)),ignoring_venue=len(a.drop_duplicates(keys)),
        decisions=len(records),protocols=int(hist.freeze.nunique()),reviewed_by_agent=int(hist.loc[hist["round"]>10,"n"].sum()),
        l1_positive=int(stages.loc[stages.stage.eq("L1"),"skill"].gt(0).sum()))
    assert overview["reviewed_by_agent"]==sum(g["n"] for k,g in read("reconciliation.json").items() if int(k.split("-")[0][1:])<=204)
    put("r205/counts.json",overview)
    print(overview)
if __name__=="__main__":
    main()
