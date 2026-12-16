"""Count version-level validity and compare the available XML observations to the quoted CSV panel."""
from get1747 import Path,hashlib,folder,root,ET,series,request,fetch,ThreadPoolExecutor
from update import read
from turn422 import out,pd
import numpy as np
allkeys=[(series(k,g),"2004-09-06","2026-12-15") for k in [1,2,5,10] for g in ["G_N_A","G_N_C"]]
cases=allkeys+[(series(2,"G_N_A"),"2004-09-06","2004-09-30"),(series(2,"G_N_A"),"2025-12-01","2025-12-31")]
def get():
    folder.mkdir(exist_ok=True)
    with ThreadPoolExecutor(2) as pool:list(pool.map(fetch,cases))
def run():
    Path("r1747").mkdir(exist_ok=True)
    rows=[]
    for key,start,end in cases:
        f=folder/(key+"-"+start+"-"+end+".xml")
        series_data=root/(key+".csv")
        assert hashlib.sha256(series_data.read_bytes()).hexdigest()==read("r1735/sources.json")[key]["sha256"]
        original=pd.read_csv(series_data).set_index("TIME_PERIOD").OBS_VALUE.loc[start:end]
        t=ET.parse(f)
        groups=t.findall(".//{*}DataSet")
        items=[]
        for g in groups:
            for o in g.findall(".//{*}Obs"):
                items.append(dict(day=o.find("{*}ObsDimension").attrib["value"],value=float(o.find("{*}ObsValue").attrib["value"]),
                  date=g.attrib.get("validFromDate"),has_obs=any("valid" in v.lower() for v in o.attrib)))
        a=pd.DataFrame(items)
        assert len(groups)==1 and a.day.is_unique and not a.has_obs.any()
        assert (pd.to_datetime(a.date,utc=True).dt.date>pd.to_datetime(a.day).dt.date).all()
        b=a.set_index("day").value.sort_index()
        assert b.index.equals(original.index)
        diff=(original-b).abs().max()
        assert diff<1.e-8
        rows.append(dict(key=key,start=start,end=end,url=request(key,start,end),sha256=hashlib.sha256(f.read_bytes()).hexdigest(),
             rows=len(a),datasets=len(groups),stamp=a.date.iloc[0],duplicates=a.day.duplicated().sum(),per_obs=a.has_obs.sum(),maxdiff=diff))
    dst=Path("r1747/checks.csv")
    if dst.exists():assert pd.read_csv(dst).sha256.tolist()==[r["sha256"] for r in rows]
    out(pd.DataFrame(rows),dst)
    print(len(rows))
if __name__=="__main__":run()
