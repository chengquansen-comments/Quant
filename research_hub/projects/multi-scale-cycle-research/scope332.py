from scope283 import one,lineage,pd,write,put,read
def describe(row):
    n=int(row["path"].split("/")[0][1:])
    if n<=283:return one(row)
    key=row["asset"]
    variant=row["id"].split("-")[-1]
    suffix=("-"+key+"-"+variant) if n==301 else "" if n==330 else "-"+key
    a=pd.read_csv(f".local/r{n}{suffix}.csv",index_col=0,parse_dates=[0])
    assert a.index.is_unique and len(a)==row["n"]
    tags={295:"ny1345_range",301:"ny_pre_"+variant,309:"ny0815_range",326:"ny0830_comovement",330:"ny0900_excursion"}
    return pd.DataFrame(dict(id=row["id"],asset=key,anchor=a.index,end=a.index,task=tags[n],venue="primary" if key=="SOXS" else "mark",y=a.y.values,clock=a.index))
if __name__=="__main__":
    rows=[r for r in read("ledger.json") if r["stage"]=="L2" and int(r["path"].split("/")[0][1:])<=332]
    h=pd.DataFrame(lineage(rows))
    a=pd.concat([describe(r) for r in rows],ignore_index=True)
    key=["asset","task","anchor","end"]
    by=a.groupby(key+["venue"]).y
    assert abs(by.max()-by.min()).max()<1e-9
    checks={k:v for k,v in read("reconciliation.json").items() if int(k.split("-")[0][1:])<=332}
    n=sum(x["n"] for x in checks.values())
    assert n==41294 and len(a)==n+5560+1924
    early=read("r283/scope.json")
    overview=dict(decisions=len(rows),protocols=int(h.freeze.nunique()),comparison_rows=len(a),
        primary_rows=n+5560,reviewed_by_agent=n,self_review=5560,shared_version_rows=1924,lag_checks_excluded=1924,
        with_venue=len(a.drop_duplicates(key+["venue"])),ignoring_venue=len(a.drop_duplicates(key)),
        independent_forward_ordinary=1,forward_rows=4,covered_through=332)
    assert overview["ignoring_venue"]==early["ignoring_venue"]+n-early["reviewed_by_agent"]
    print(overview)
    write(h,"r332/commits.csv")
    put("r332/scope.json",overview)
