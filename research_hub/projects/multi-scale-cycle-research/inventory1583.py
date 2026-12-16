"""Freeze the published ALFRED calendar independently of subsequent CSV retrieval."""
from brent1583 import pd,Path,hashlib,root,daylist,out,name,design
from update import put,read
def run():
    p=Path("r1583")
    p.mkdir(exist_ok=True)
    times=daylist(name)
    docs=dict(sha256=hashlib.sha256((root/(name+".html")).read_bytes()).hexdigest(),series=name,
              url="https://alfred.stlouisfed.org/series/downloaddata?seid="+name,
              first=times[0],last=times[-1],vintages=len(times),batches=(len(times)+9)//10)
    if (p/"calendar.json").exists():assert read(p/"calendar.json")==docs
    else:put(p/"calendar.json",docs)
    out(pd.DataFrame(dict(version=times,group=[i//10 for i in range(len(times))])),p/"versions.csv")
if __name__=="__main__":run()
