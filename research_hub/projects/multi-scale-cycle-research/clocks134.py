"""Audit explicit timestamps separately from code-level maturity rules."""
from pathlib import Path
import re
import pandas as pd
from signals21 import write,prices
from update import read

root=Path(".local")
def read_frame(k):
    z=pd.read_csv(root/(k+".csv"),index_col=0)
    z.index=pd.to_datetime(z.index)
    return z
def audit():
    rows=[]
    for p in sorted(root.glob("r[0-9]*.csv")):
        m=re.match(r"r(\d+)",p.name)
        if not m or int(m[1])>132 or p.stem in ("r131-overlap","r58-interim"):
            continue
        cols=pd.read_csv(p,nrows=0).columns
        if "y" not in cols:
            continue
        a=read_frame(p.stem)
        col=next((q for q in ["last_train_end","last_label","latest","last_train","last_error"] if q in cols),None)
        row=dict(file=p.stem,n=len(a),first=a.index.min().date(),last=a.index.max().date(),field=col or "unrecorded",
            end_recorded="end" in cols)
        if col:
            t=pd.to_datetime(a[col])
            q=a.index.to_period("Q")
            prior=(q.start_time-t).dt.days
            row.update(folds=q.nunique(),min_days_to_quarter=prior.min(),missing=t.isna().sum(),
                       violations=prior.le(0).sum(),inconsistent_folds=int((t.groupby(q).nunique()>1).sum()))
        if "end" in cols:
            e=pd.to_datetime(a.end)
            row["invalid_end"]=int((e.isna()|(e<a.index)).sum())
        rows.append(row)
    out=pd.DataFrame(rows)
    for k in ["violations","missing","invalid_end","inconsistent_folds"]:
        assert out[k].fillna(0).sum()==0,(k,out[out[k]>0])
    write(out,"r133/clocks.csv")
    print(out.groupby("field").n.agg(["size","sum"]))
def pair(first,second,calendar=""):
    a=read_frame(first)
    b=read_frame(second)
    if "end" in a:
        end=pd.to_datetime(a.end).max()
    elif first=="r62-ETHUSDT":
        end=a.index.max()+pd.Timedelta(days=1)
    else:
        raise ValueError(first)
    tick=b.index.min()
    if "origin" in b:
        anchor=pd.to_datetime(b.origin).min()
    elif calendar=="previous":
        ix=prices["SOXS"].index
        anchor=ix[ix.get_loc(tick)-1]
    else:
        anchor=tick
    return dict(discovery=first,review=second,end=end.date(),first=tick.date(),anchor=anchor.date(),
        to_first_days=(tick-end).days,to_anchor_days=(anchor-end).days)
def boundaries():
    rows=[]
    for k in ("SMH","SOXX"):
        rows.append(pair("r03-"+k,"r04-"+k))
    for k in ("BTCUSDT","ETHUSDT"):
        rows.append(pair("r28-"+k,"r30-"+k))
    for k in ("BTC20USDT","Z2ALTUSDT","RATIOUSDT"):
        rows.append(pair("r51-"+k,"r54-"+k))
    for j in range(1,5):
        rows.append(pair("r73-"+str(j),"r74-"+str(j)))
    for args in [("r07-excursion","r08-SOXS"),("r22-ETHUSDT","r23"),("r35-SOXS","r36"),
        ("r62-ETHUSDT","r63"),("r69-SOXS","r70"),("r101-risk","r102","previous"),
        ("r118","r119","previous"),("r125-1","r126"),("r130-ETHUSDT","r131"),
        ("r85-SMH","r86-SMH"),("r85-BTCUSDT","r86-BTCUSDT")]:
        rows.append(pair(*args))
    out=pd.DataFrame(rows)
    assert (out.to_anchor_days>=0).all() and (out.to_first_days>=0).all()
    write(out,"r134/boundaries.csv")
    m=read("r131/results.json")
    other=read("r131/independent.json")
    assert list(m["training"].values())==[v for k,v in other["training"].items() if k.startswith("2026-")]
    assert Path("r131/invalid_overlap.json").exists()
    print(len(out),out.to_anchor_days.value_counts())
if __name__=="__main__":
    for k in ["r133","r134"]:
        Path(k).mkdir(exist_ok=True)
    audit()
    boundaries()
