"""Use monthly MIR data only for ex-post revision checks."""
from mirhistory1749 import root,urls,ET,Path,hashlib
from turn422 import pd,out
def run():
    p=Path("r1749");p.mkdir(exist_ok=True)
    summary=[];values=[]
    for name,link in urls().items():
        f=root/(name+".xml")
        x=ET.parse(f);d=x.findall(".//{*}DataSet")
        assert len(d)==1
        meta={k.get("id"):k.get("value") for k in x.findall(".//{*}Series/{*}Attributes/{*}Value")}
        obs=x.findall(".//{*}Obs")
        assert len(obs)==286 and meta["UNIT"]=="PCPA"
        summary.append(dict(axis=name,url=link,file=f.name,title=meta["TITLE"],stamp=d[0].attrib["validFromDate"],
            sha256=hashlib.sha256(f.read_bytes()).hexdigest()))
        for u in obs:
            q=u.find("{*}ObsDimension").get("value")
            assert not any("valid" in k.lower() for k in u.attrib)
            values.append(dict(axis=name,period=q,snapshot=float(u.find("{*}ObsValue").get("value"))))
    path=p/"sources.csv"
    if path.exists():assert pd.read_csv(path).sha256.tolist()==[r["sha256"] for r in summary]
    out(pd.DataFrame(summary),path)
    t=pd.DataFrame(values)
    assert t.pivot(index="period",columns="axis",values="snapshot").notna().all().all()
    out(t,p/"latest.csv")
if __name__=="__main__":run()
