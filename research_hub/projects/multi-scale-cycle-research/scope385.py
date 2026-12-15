from scope332 import describe,lineage,pd,read,put,write
from screen import prices,Path
def labels(row):
    n=int(row["path"].split("/")[0][1:])
    if n<=332:return describe(row)
    assert n in (347,378,382)
    k=row["asset"]
    suffix="-"+k if n==347 else ""
    x=pd.read_csv(f".local/r{n}{suffix}.csv",index_col=0,parse_dates=[0])
    assert x.index.is_unique and len(x)==row["n"]
    anchor=x.index
    if n==382:
        t=prices["SOXS"].index
        j=t.get_indexer(x.index)
        assert min(j)>=1
        anchor=t[j-1]
        assert pd.DatetimeIndex(x.end).equals(t[j+4])
    end=pd.DatetimeIndex(x.end) if n!=378 else x.index
    if n==347:assert end.equals(anchor+pd.Timedelta(days=1))
    task={347:"log_share_20UTC",378:"ny1345_1415",382:"short_event"}[n]
    return pd.DataFrame(dict(id=row["id"],asset=k,anchor=anchor,end=end,task=task,venue="primary",y=x.y.values,clock=x.index))
def main():
    Path("r385").mkdir(exist_ok=True)
    tests=[r for r in read("ledger.json") if r["stage"]=="L2" and int(r["path"].split("/")[0][1:])<=384]
    h=pd.DataFrame(lineage(tests))
    a=pd.concat([labels(r) for r in tests],ignore_index=True)
    ids=["asset","task","anchor","end"]
    strict=ids+["venue"]
    by=a.groupby(strict).y
    assert abs(by.max()-by.min()).max()<1e-9
    prev=read("r332/scope.json")
    audit={k:v for k,v in read("reconciliation.json").items() if int(k.split("-")[0][1:])<=384}
    n=sum(x["n"] for x in audit.values())
    assert n==44863 and len(a)==n+prev["self_review"]+prev["shared_version_rows"]
    x=a[a.id=="BEFORE-AFTER"]
    reference=a[a.id=="PRE-UPDATE-SOXS"]
    assert len(x.merge(reference,on=ids))==len(x)==948
    dates=a.drop_duplicates(ids)
    counts=dict(decisions=len(tests),protocols=int(h.freeze.nunique()),comparison_rows=len(a),
        shared_versions=prev["shared_version_rows"],primary_rows=n+prev["self_review"],reviewed_by_agent=n,
        self_review=prev["self_review"],with_venue=len(a.drop_duplicates(strict)),ignoring_venue=len(dates),
        extra_lag_checks=prev["lag_checks_excluded"],extra_common_checks=audit["R382"]["common"]["n"],
        ordinary_origins=1,ordinary_rows=4,through=384)
    assert counts["ignoring_venue"]==prev["ignoring_venue"]+3*743+392
    write(h,"r385/commits.csv")
    put("r385/scope.json",counts)
    print(counts)
if __name__=="__main__":main()
