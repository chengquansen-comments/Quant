"""Run after both prediction engines. Persist aggregate checks, never per-row files."""
from update import put,read
from pathlib import Path
import pandas as pd
import numpy as np

def compare(n,asset,columns):
    suffix="-"+asset if asset else ""
    a,b=[pd.read_csv(f".local/{prefix}{n}{suffix}.csv",index_col=0) for prefix in ["r","review"]]
    if n==222:
        a=a.rename(columns={"target":"y"})
        b=b.rename(columns={"target":"y"})
    assert a.index.equals(b.index) and a.index.is_unique and a.index.is_monotonic_increasing
    if n==119:
        from precision119 import measure
        measure()
        diagnostic=read("r119/precision.json")
        assert (a.y-b.y).abs().max()<=diagnostic["main_max"]+1e-13
        assert a.y.ge(.15).equals(b.y.ge(.15))
    elif n==267:
        stats=read("r267/precision.json")[asset]
        assert stats["vs_log1p"]<1e-12 and stats["log1p_worst"]<1e-13 and stats["decimal_worst"]<1e-12
        assert (a.y-b.y).abs().max()==stats["largest"]<1e-12
    elif n==202:
        rv=pd.read_csv(f".local/mark173/{asset}.csv",index_col=0,parse_dates=[0]).rv
        reference=rv.loc[pd.to_datetime(a.index)+pd.Timedelta(days=1)].values
        assert np.allclose(a.y,reference,atol=1e-13,rtol=0)
        bound=read("r202/independent.json")[asset]["audit"]["max_rv_difference"]
        assert bound<1e-10 and np.max(abs(b.y.values-reference))<=bound+1e-14
    else:
        assert np.allclose(a.y,b.y,rtol=0,atol=1e-13)
    names=columns.split()
    err=(a[names]-b[names]).abs()
    assert np.isfinite(err.values).all() and err.max().max()<1e-9
    return dict(n=len(a),first=a.index.min(),last=a.index.max(),
        label_max=float((a.y-b.y).abs().max()),model_max=err.max().to_dict())

def reconcile():
    result={}
    for n,keys,cols in [(70,[""],"B X U T TD TDV Down EWMA fast control"),(63,[""],"C Civ Crv HAR HARiv HARrv"),(23,[""],"U T TD TDV EWMA EWMAx Down Downx B Bx fast control"),
        (30,["BTCUSDT","ETHUSDT"],"C X HAR Hplus"),
        (33,["SOLUSDT","BNBUSDT"],"C X HAR Hplus full Hfull"),
        (36,[""],"C Cplus HAR HARplus"),
        (54,["BTC20USDT","Z2ALTUSDT","RATIOUSDT"],"C Cweekend HAR HARweekend")]:
        for asset in keys:
            out=compare(n,asset,cols)
            key=f"R{n}"+("-"+asset if asset else "")
            result[key]=out
            r=read(f"r{n}/results.json")
            if asset:
                r=r[asset]
            assert r["n"]==out["n"]
    for asset in ("BTCUSDT","ETHUSDT"):
        result["R202-"+asset]=compare(202,asset,"C Call HAR HARall")
        result["R160-"+asset]=compare(160,asset,"C X HAR Hplus")
        data=compare(147,asset,"C Cq Cn Cqn HAR HARq HARn HARqn")
        delayed=pd.read_csv(f".local/lag147-{asset}.csv",index_col=0)
        ref=pd.read_csv(f".local/review147-{asset}.csv",index_col=0)
        assert delayed.index.equals(ref.index)
        for model in ("C","Cq","Cn","Cqn","HAR","HARq","HARn","HARqn"):
            err=(delayed[model]-ref["lag_"+model]).abs().max()
            assert err<1e-9
            data["model_max"]["lag_"+model]=err
        result["R147-"+asset]=data
    for k in ("z","q"):
        code="R267-"+k
        cols="U latest priorweek S C Sfull Cfull Sweekend Cweekend"
        result[code]=compare(267,k,cols)
        result[code]["delayed"]=compare(267,k+"-lag",cols)
    for k in ("BTCUSDT","ETHUSDT","SOXS"):
        result["R309-"+k]=compare(309,k,"scheduled U W A S C Sx Cx")
        result["R295-"+k]=compare(295,k,"scheduled U W A S C Sx Cx")
    for key in read("r301/results.json"):
        result["R301-"+key]=compare(301,key,"scheduled U W A S C Sx Cx")
    for k in ("BTCUSDT","ETHUSDT"):
        result["R326-"+k]=compare(326,k,"scheduled U A H S C Sx Cx")
    result["R330"]=compare(330,"","scheduled U gap S0 C0 S1 C1 S2 C2 S3 C3")
    for key in ("BTC20USDT","Z2ALTUSDT","RATIOUSDT"):
        result["R347-"+key]=compare(347,key,"scheduled U W A H S C Sx Cx")
    result["R378"]=compare(378,"","scheduled U W A S C Sx Cx")
    result["R382"]=compare(382,"","U gap S C Sx Cx")
    result["R382"]["common"]=compare(382,"common","S0820 C0820 S0850 C0850")
    result["R389"]=compare(389,"","Down B DG BG sector tech realized close_p morning_p")
    a,b=[pd.read_csv(f".local/{tag}389.csv",index_col=0).future for tag in ("r","review")]
    assert a.isna().equals(b.isna()) and a.count()==254 and (a-b).abs().max()<1e-12
    result["R389"]["future_max"]=float((a-b).abs().max())
    result["R250"]=compare(250,"","U T EWMA S0 C0 S C Sx Cx Sy Cy alt_U alt_T alt_EWMA alt_S0 alt_C0 alt_S alt_C alt_Sx alt_Cx alt_Sy alt_Cy")
    result["R240"]=compare(240,"","U UE gap raw_S raw_C S C Splus Cplus")
    result["R235"]=compare(235,"","U T S0 C0 S C Sx Cx Sp Cp Sw Cw")
    result["R222"]=compare(222,"","lag iv blend S Splus C Cplus log_S log_Splus log_C log_Cplus U log_U")
    result["R211"]=compare(211,"","S Splus C Cplus Sown Cown gap U")
    result["R180"]=compare(180,"","Sdirect Shazard Cdirect Chazard")
    result["R131"]=compare(131,"","U T TD TDV Down EWMA B X fast control")
    result["R126"]=compare(126,"","U S C SG CG P PZ")
    result["R119"]=compare(119,"","structural SG CG U S C scaled gap")
    result["R102"]=compare(102,"","U gap B BG Down DG")
    for k in ("SMH","BTCUSDT"):
        result["R86-"+k]=compare(86,k,"B shape Down EWMA U T TD TDV")
    for j in range(1,5):
        result[f"R74-age{j}"]=compare(74,str(j),"B S C Splus Cplus curve Down EWMA U")
    put("reconciliation.json",result)
    print("Rows matched across implementations",sum(x["n"] for x in result.values()))
if __name__=="__main__":
    reconcile()
