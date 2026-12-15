"""Reuse named ALFRED releases; bounded retries only for incomplete downloads."""
from get637 import base,fetch,urlopen,pd,time,ThreadPoolExecutor
from get485 import links,get,root
def supplemental():
    for k in ["TDSP","MDSP","CDSP"]:
        p=base/f"{k}-latest.csv"
        if p.exists():continue
        u=f"https://alfred.stlouisfed.org/graph/alfredgraph.csv?id={k}&vintage_date=2026-09-30&cosd=2003-01-01&coed=2026-09-30"
        for j in range(3):
            try:
                b=urlopen(u,timeout=20).read(100000)
                assert b.startswith(("observation_date,"+k+"_20260930").encode())
                p.write_bytes(b)
                break
            except Exception as e:print(k,type(e).__name__);time.sleep(.7)
    p=root/"rcon_first_second_third.xlsx"
    if not p.exists():get(links("rcon")[p.name],p)
def retry():
    path=base/"first.csv"
    table=pd.read_csv(path)
    todo=[(pd.Period(t.t),t.key) for t in table.itertuples()
          if t.status not in ("403","404","429","ok","cached") and not (base/f"{t.t}-{t.key}.csv").exists()]
    print(len(todo),flush=True)
    with ThreadPoolExecutor(3) as pool:
        for k,s in zip(todo,pool.map(fetch,todo)):print(k,s,flush=True)
if __name__=="__main__":
    supplemental()
    retry()
