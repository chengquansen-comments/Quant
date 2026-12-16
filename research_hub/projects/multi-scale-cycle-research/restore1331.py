"""Finish only missing ALFRED requests. Preserve every successful archive, recover smaller groups if necessary."""
from get1331 import root,pd,out,design,types,Path,dates,retrieve,ThreadPoolExecutor,hashlib
def run():
    target=Path("r1331/registry.csv")
    if target.exists():raise RuntimeError("Registry already frozen")
    d=pd.read_csv(root/"steps.csv")
    calendars=pd.read_csv(root/"dates.csv")
    records=[]
    for k in types:
        v=calendars[calendars.series==k].version.tolist()
        assert v==dates(k)
        records.extend(design(k,v[i:i+10]) for i in range(0,len(v),10))
    assert d[list(records[0])].to_dict("records")==records
    requests=d[d.status.ne("ok")].to_dict("records")
    recovered={}
    for length in [10,5,1]:
        if not requests:break
        tasks=[]
        for item in requests:
            days=item["url"].split("&vintage_date=")[1].split("&")[0].split(",")
            tasks.extend(design(item["series"],days[i:i+length]) for i in range(0,len(days),length))
        with ThreadPoolExecutor(2) as pool:answers=list(pool.map(retrieve,tasks))
        requests=[r for r in answers if r["status"]!="ok"]
        for r in answers:
            if r["status"]=="ok":recovered[r["file"]]=r
        print(length,len(tasks),len(requests),flush=True)
    material=d[d.status=="ok"].to_dict("records")+list(recovered.values())+requests
    a=pd.DataFrame(material).sort_values(["series","start"])
    expected=calendars.groupby("series").size().to_dict()
    assert a.groupby("series").n.sum().to_dict()==expected
    assert not a.duplicated(["series","start"]).any()
    for item in material:
        if item["status"]=="ok":assert hashlib.sha256((root/item["file"]).read_bytes()).hexdigest()==item["sha256"]
    out(d[["series","start","end","n","status"]],"r1331/retrieval.csv")
    out(calendars,"r1331/calendar.csv")
    out(a,target)
    print(a.groupby(["series","status"]).n.sum())
if __name__=="__main__":run()
