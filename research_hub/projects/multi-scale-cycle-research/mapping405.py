from index404 import labels,inputs,frames,first,rolling,Path,write,pd,np
from vintage396 import vintages
from extend393 import extract
from update import put
def combined():
    original=labels()
    old,prior=inputs()
    recent=frames()[1]
    d=extract()[0]
    new=vintages()[-1][1]["SOXX"]
    t=pd.concat([old,new.loc[new.index>old.index[-1]]*3])
    assert d.index.equals(t.index)
    ref=pd.concat([original,recent]).copy()
    values=rolling(d.close.iloc[:-1])
    elapsed=rolling(d.index.to_series().diff().dt.days.iloc[1:])*.05/365
    charges=(values*elapsed).cumsum(axis=1)
    real=(rolling(d.high.iloc[1:])*1.00036+charges)/values[:,[0]]-1
    assert (first(real>=.15)==ref.actual).all()
    ref["real_loss"]=real.max(axis=1)
    rows=[]
    for mode in ["joined","current"]:
        close=np.lib.stride_tricks.sliding_window_view(t.close.values,6).copy()
        low=rolling(t.low.iloc[1:]).copy()
        if mode=="current":
            close[-37:]=np.lib.stride_tricks.sliding_window_view(new.loc[recent.index[0]:,"close"].values,6)
            low[-37:]=rolling(new.loc[recent.index[0]:,"low"].iloc[1:])
        change=1-3*(close[:,1:]/close[:,:-1]-1)
        counter=1-3*(low/close[:,:-1]-1)
        positions=np.c_[np.ones(len(change)),change.cumprod(axis=1)[:,:-1]]
        trial=positions*counter*1.00036+(positions*elapsed).cumsum(axis=1)-1
        single=(values*counter*1.00036+charges)/values[:,[0]]-1
        threshold=first(low<=.95*close[:,[0]])
        rel=pd.DataFrame(dict(replica=first(trial>=.15),one_day=first(single>=.15),proxy_low=threshold,
            replica_loss=trial.max(axis=1),one_day_loss=single.max(axis=1)),index=ref.index)
        if mode=="joined":comparison=rel
        else:
            for k in ["replica","one_day","proxy_low"]:
                assert rel.loc[original.index,k].eq(original[k]).all()
                if k!="one_day":assert rel.loc[recent.index,k].eq(recent[k]).all()
                rows.append(dict(method=k,changed=rel[k].ne(comparison[k]).sum(),
                    peak_sensitivity=(rel[k+"_loss"]-comparison[k+"_loss"]).abs().max() if k!="proxy_low" else None))
        for k in rel:ref[k]=rel[k]
    fields=["actual","closing","proxy_close","proxy_low","replica","one_day","real_loss","replica_loss","one_day_loss"]
    return ref[fields],pd.DataFrame(rows)
def audit(a,b):
    assert len(a)==2551 and a.index.equals(b.index)
    diffs=(a-b[a.columns]).abs().max()
    assert diffs.iloc[:6].eq(0).all() and diffs.iloc[6:].lt(1e-11).all()
    return dict(n=len(a),labels=6,first_day_errors=int(diffs.iloc[:6].sum()),max_peak_difference=float(diffs.iloc[6:].max()))
if __name__=="__main__":
    Path("r405").mkdir(exist_ok=True)
    a,b=combined()
    a.to_csv(".local/r405.csv",index_label="day")
    print(b.to_string(index=False))
    write(b,"r405/scale.csv")
    p=Path(".local/review405.csv")
    if p.exists():
        # The original reconciliation compared both persisted CSVs.
        right=pd.read_csv(p,parse_dates=[0],index_col=0)
        audit(a,right)  # also require the in-memory matrix to pass
        v=audit(pd.read_csv(".local/r405.csv",parse_dates=[0],index_col=0),right)
        put("r405/reconciled.json",v)
        print(v)
