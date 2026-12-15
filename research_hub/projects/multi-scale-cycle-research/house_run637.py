"""Offline receipt and data gate for US household debt vintage runs."""
from house643 import base,pd,Path,hashlib,keys,quarters,archives,bridge,compare,cross,put
from scan637 import scan
from turn422 import out
from components655 import household,rate_bridge,measure
from update import read
def main():
    first=base/"first.csv"
    completed=pd.read_csv(first)
    assert len(completed)==len(keys)*len(quarters)
    assert not completed.duplicated(["t","key"]).any()
    assert set(completed.t)==set(map(str,quarters)) and set(completed.key)==set(keys)
    available=scan()
    if "extra" in available.status.values:raise ValueError("Unexpected early rows in a current series")
    out(available,"r637/clock.csv")
    count=available.groupby(["item","status"]).size().reset_index(name="n")
    out(count,"r637/coverage.csv")
    ticket={"initial":hashlib.sha256(first.read_bytes()).hexdigest(),"requests":len(completed),
          "no_reply":len(completed)-len(available),"returned":len(available)}
    if Path("r637/audit.json").exists():assert read("r637/audit.json")==ticket
    else:put("r637/audit.json",ticket)
    print(ticket)
    bridge()
    d=archives()
    print(d.groupby("method").agg(n=("method","size"),total=("TDSP_lag","count"),
      mortgage=("MDSP_lag","count"),consumer=("CDSP_lag","count"),peak=("add_gap","max")))
    compare(d)
    cross(d)
    t=household()
    rate_bridge(t)
    measure(t)
if __name__=="__main__":main()
