from sip67 import prepare,touch,pd,np,Path,json,write
from participation24 import score

def compare(d,h,o,c,a):
    first=touch(d,.05)
    valid=a.full.rolling(5).sum().shift(-5).eq(5)
    timed=d.copy()
    timed["high"]=h.max(axis=1)
    timed["open"]=o[0]
    q=touch(timed,.05)
    five=valid.reindex(q.index)
    six=five&a.full.reindex(q.index)
    assert q.loc[five,"first"].gt(0).equals(first.loc[five,"first"].gt(0))
    alt=timed.copy()
    alt["close"]=c[25]
    w=touch(alt,.05)
    old=q.loc[six,"first"].gt(0)
    new=w.loc[six,"first"].gt(0)
    delta=(c[25]/d.close-1).abs()[a.full]*1e4
    out=dict(five=int(five.sum()),n=int(six.sum()),different_first_day=int((q["first"]!=first["first"])[five].sum()),
        daily_open=int(first.loc[five,"at_open"].sum()),bar_open=int(q.loc[five,"at_open"].sum()),
        different_at_open=int(first.at_open.ne(q.at_open)[five].sum()),
        median_bp=delta.median(),p95_bp=delta.quantile(.95),largest_bp=delta.max(),worst=str(delta.idxmax().date()),
        original=int(old.sum()),bar_anchor=int(new.sum()),original_only=int((old&~new).sum()),bar_only=int((new&~old).sum()))
    assert out["bar_open"]==114 and out["five"]==2291
    print(out)
    Path("r68/checks.json").write_text(json.dumps(out,indent=2,allow_nan=False)+"\n",encoding="utf8")
def variance(d,h,o,c,a):
    x=np.log(c).diff(axis=1)
    x[0]=np.log(c[0]/o[0])
    rv=x.pow(2).sum(axis=1,min_count=26).pow(.5).where(a.full)
    from sip67 import source
    b,_=source()
    low=b.groupby("day").l.min().reindex(d.index)
    control=np.log(h.max(axis=1)/low).where(a.full)
    assert rv.count()==control.count()==int(a.full.sum())
    score("r69",[("SOXS",rv,control,None,"2023")])
if __name__=="__main__":
    for folder in ("r68","r69"):
        Path(folder).mkdir(exist_ok=True)
    d,h,o,c,a,info=prepare()
    assert info==json.loads(Path("r66/checks.json").read_bytes())
    compare(d,h,o,c,a)
    variance(d,h,o,c,a)
