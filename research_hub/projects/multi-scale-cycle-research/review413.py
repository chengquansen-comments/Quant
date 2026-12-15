"""R413 independent code self-review, including training membership and QR ridge."""
import json,hashlib,csv
from pathlib import Path
from datetime import date
import openpyxl
import numpy as np

def quarter(t):
    return f"{t//4}Q{t%4+1}"
def d(t):
    return date(t//4,3*(t%4)+1,1)
def source():
    root=Path(".local")
    for name,item in json.loads(Path("r411/inputs.json").read_bytes()).items():
        assert hashlib.sha256((root/name).read_bytes()).hexdigest()==item["sha256"]
    book=openpyxl.load_workbook(root/"routput_first_second_third.xlsx",data_only=True,read_only=True)
    g={r[0].replace(":",""):r[1] for r in list(book["DATA"].values)[5:] if isinstance(r[1],(float,int))}
    book.close()
    with (root/"DFEDTARU411.csv").open() as f:
        rates={date.fromisoformat(r["observation_date"]):float(r["DFEDTARU"]) for r in csv.DictReader(f)}
    policy=lambda t:rates[max(day for day in rates if day<d(t+1))]
    with Path("r188/vintages.csv").open() as f:
        lock={(r["quarter"],r["series"]):r["sha256"] for r in csv.DictReader(f) if r["status"]=="OK"}
    rows={}
    for t in range(2010*4+1,2026*4+3):
        if d(t+3)>date(2026,12,15) or quarter(t+1) not in g or quarter(t-1) not in g:continue
        x=[g[quarter(t-1)],policy(t)-policy(t-1)]
        for k in ["DRSDCILM","DGS2","DRTSCILM"]:
            f=root/"survey188"/(quarter(t)+"-"+k+".csv")
            assert lock[quarter(t),k]==hashlib.sha256(f.read_bytes()).hexdigest()
            with f.open() as h:
                a=list(csv.reader(h))[1:]
            vals={date.fromisoformat(day):float(v) for day,v in a if v and v!="."}
            assert max(vals)<d(t+1)
            if k=="DGS2":x.append(vals[max(vals)]-vals[max(day for day in vals if day<d(t))])
            else:x.append(vals[d(t)])
        rows[t]=(x,g[quarter(t+1)])
    return rows

def check():
    x=source()
    assert len(x)==60
    with Path("r413/predictions.csv").open() as f:
        ref={(r["mode"],r["origin"]):r for r in csv.DictReader(f)}
    gaps=[]
    counts={}
    for mode in ["clean","full"]:
        a={q:z for q,z in x.items() if mode=="full" or 2020 not in [(q-1)//4,(q+1)//4]}
        counts[mode]=0
        for t,(features,y) in a.items():
            train=[q for q in a if d(q+3)<d(t+1)]
            if len(train)<20:continue
            r=ref.pop((mode,quarter(t)))
            counts[mode]+=1
            assert len(train)==int(r["n"]) and quarter(max(train)+2)==r["last"] and quarter(t+1)==r["target"]
            X=np.array([a[i][0] for i in train])
            Y=np.array([a[i][1] for i in train])
            vals=dict(U=Y.mean(),hold=features[0],y=y)
            for k,idx in {"S":[0,1],"Sx":[0,1,4],"C":[0,1,2,3],"Cx":[0,1,2,3,4]}.items():
                # Fit in original units with penalties equal to training scales.
                design=np.column_stack((np.ones(len(train)),X[:,idx]))
                scale=design[:,1:].std(axis=0)
                penalty=np.diag(np.r_[0,np.where(scale>0,scale,1)])
                Q,R=np.linalg.qr(np.vstack((design,penalty)))
                beta=np.linalg.solve(R,Q.T@np.r_[Y,np.zeros(len(idx)+1)])
                vals[k]=beta@np.r_[1.,np.array(features)[idx]]
            gaps.extend(abs(v-float(r[k])) for k,v in vals.items())
    assert not ref and max(gaps)<1e-8
    return dict(method="independent code self-review, upper target bound and unscaled QR",
        counts=counts,comparisons=len(gaps),max_abs_difference=float(max(gaps)))
if __name__=="__main__":
    print(json.dumps(check(),indent=2))
