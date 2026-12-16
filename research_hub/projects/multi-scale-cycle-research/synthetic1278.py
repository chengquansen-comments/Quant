"""Deterministic in-memory checks. Never score partial real financial-condition archives."""
import financial1278 as f
import endpoints1276 as e
import financial1275 as b
from financial1278 import pd,np,names
from unittest.mock import patch
def run():
    store={}
    original=pd.read_csv
    rng=np.random.default_rng(1278)
    dates=pd.period_range("2012-01","2026-11",freq="M")
    x=pd.DataFrame(dict(month=dates,end=[t.end_time.normalize() for t in dates]))
    for k in names:
        for h in ["","4","13"]:x[k+h]=rng.normal(size=len(x))
    x=x[x.month!=pd.Period("2016-12")].copy()
    def read(path,*args,**kwargs):
        if str(path)=="r1274/observed.csv":return x.copy()
        return original(path,*args,**kwargs)
    def save(data,path):store[path]=data.copy()
    with patch.object(pd,"read_csv",read),patch.object(f,"out",save),patch.object(e,"out",save),patch.object(b,"out",save):
        data=f.dataset()
        data["y"]=rng.normal(size=len(data))
        data["hold"]=rng.normal(size=len(data))
        assert not data.duplicated(["month","k","h"]).any()
        with patch.object(f,"dataset",lambda:data):f.run()
        a=store["r1277/paths.csv"]
        assert len(store["r1277/metrics.csv"])==48 and len(store["r1278/scores.csv"])==12
        assert (a["last"]<a.month).all() and a.n_train.min()==60
        assert (store["r1276/financial.csv"].latest_survey.dt.to_period("M")<=x.month.reset_index(drop=True)).all()
        assert not store["r1276/cross.csv"].query("month==@dates[60]")["cross"].any()
        army={}
        for t in dates[:8]:
            fridays=pd.date_range(end=t.end_time.normalize()-pd.Timedelta(days=5),periods=16,freq="W-FRI")
            z=pd.DataFrame(rng.normal(size=(len(fridays),5)),index=fridays,columns=names)
            army[t]=(fridays[-1],z)
        e.bridge(army);b.revisions(army)
        assert set(store["r1274/bridge.csv"].weeks)=={4,13}
        print("Synthetic checks passed",len(store))
if __name__=="__main__":run()
