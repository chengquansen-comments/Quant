from pathlib import Path
from collections import defaultdict
import hashlib,subprocess,json
from signals21 import prices,pd,np,write
from update import read
def git(*args):
    return subprocess.check_output(["git",*args])
def lineage(records):
    changes=defaultdict(list)
    order={}
    for line in git("log","--first-parent","--reverse","--format=@%H","--relative","--name-only","--",".").decode().splitlines():
        if line.startswith("@"):
            sha=line[1:]
            order[sha]=len(order)
        elif line:
            changes[line].append(sha)
    out=[]
    for r in records:
        folder=r["path"].split("/")[0]
        n=int(folder[1:])
        rules=f"freeze{n:02}.md"
        peer=folder+("/self_review.json" if n<=10 else "/independent.json")
        f=changes[rules][0]
        res=changes[r["path"]]
        rev=changes[peer]
        assert order[f]<order[res[0]] and order[f]<order[rev[0]]
        assert git("show",f+":./"+rules).replace(b"\r\n",b"\n")==Path(rules).read_bytes().replace(b"\r\n",b"\n")
        out.append(dict(id=r["id"],round=n,decision=r["outcome"],rules=rules,freeze=f,initial=res[0],effective=res[-1],
            result_revisions=len(res)-1,review=rev[-1],review_kind="self" if n<=10 else "agent",same_commit=res[-1]==rev[-1]))
    a=pd.DataFrame(out)
    write(a,"r169/lineage.csv")
    print(len(a),a.freeze.nunique(),a.same_commit.sum(),a[a.result_revisions>0].id.tolist())

def labels(r):
    asset=r["asset"]
    n=int(r["path"].split("/")[0][1:])
    suffix="-"+asset if n in (4,8,30,33,54,86,147,160) else ""
    if n==10:
        suffix="-split"
    if n==74:
        suffix="-"+r["id"][-1]
    name=f"r{n:02}"+suffix
    f=pd.read_csv(f".local/{name}.csv",index_col=0,parse_dates=[0])
    assert len(f)==r["n"] and f.index.is_unique
    anchor=f.index
    if n in (74,126):
        anchor=pd.DatetimeIndex(f.origin)
    if n in (102,119):
        us=prices["SOXS"].index
        anchor=us[us.get_indexer(f.index)-1]
    target="range"
    if n in (8,70,74,102,126):
        target="short_event"
    if n in (4,10,23,86,131):
        target="close_event"
    if n==119:
        target="short_severity"
    if n==54:
        target="absolute_20UTC"
    if "end" in f:
        end=pd.DatetimeIndex(f.end)
    else:
        assert target=="range"
        end=f.index+pd.Timedelta(days=1)
    if asset=="SOXS" and target.startswith("short"):
        us=prices["SOXS"].index
        assert end.equals(us[us.get_indexer(anchor)+5])
    return pd.DataFrame(dict(id=r["id"],asset=asset,anchor=anchor,end=end,task=target,y=f.y.values,
        venue="Bitstamp" if n==160 else "primary",clock=f.index))
def repeated(records):
    a=pd.concat([labels(r) for r in records],ignore_index=True)
    keys=["asset","anchor","end","task"]
    strict=keys+["venue"]
    groups=a.groupby(strict).y
    error=(groups.max()-groups.min()).abs()
    assert error.max()<1e-9
    rows=[]
    for (asset,task),g in a.groupby(["asset","task"]):
        rows.append(dict(asset=asset,task=task,models=g.id.nunique(),rows=len(g),per_market=len(g.drop_duplicates(strict)),
            merged_market=len(g.drop_duplicates(keys)),distinct_clocks=g.clock.nunique(),max_repeats=g.groupby(keys).size().max()))
    out=pd.DataFrame(rows)
    print(out.to_string(index=False))
    print(out[["rows","per_market","merged_market"]].sum(),error.max())
    write(out,"r170/labels.csv")
    relationships=[]
    for i,r in enumerate(records):
        left=a[a.id==r["id"]]
        for b in records[i+1:]:
            right=a[a.id==b["id"]]
            merged=left.merge(right,on=keys)
            if len(merged):
                relationships.append(dict(a=r["id"],b=b["id"],n=len(merged),
                    shared_clock=merged.clock_x.eq(merged.clock_y).sum(),same_venue=merged.venue_x.eq(merged.venue_y).sum()))
    write(pd.DataFrame(relationships),"r170/reuse.csv")
if __name__=="__main__":
    for name in ["r169","r170"]:
        Path(name).mkdir(exist_ok=True)
    records=[r for r in read("ledger.json") if r["stage"]=="L2" and int(r["path"].split("/")[0][1:])<=168]
    lineage(records)
    repeated(records)
