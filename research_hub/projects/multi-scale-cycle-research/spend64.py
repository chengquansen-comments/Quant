from source18 import connect
from signals21 import write,pd,np,Path,hashlib,json,prices
import base64,gzip
from collections import defaultdict,Counter
SRC=Path("H:/Quant/data/local/data_center")
TAG="PaymentsToAcquirePropertyPlantAndEquipment"
WINDOW={"Q1":(80,100),"Q2":(165,195),"Q3":(250,290),"FY":(350,380)}
def decode(item):
    data=base64.b64decode(item["bytes_base64"],validate=True)
    assert hashlib.sha256(data).hexdigest()==item["sha256"]
    return json.loads(data)
def sources():
    d=connect("observations")
    refs=d.sql("""select distinct source,raw_ref from observations where series like '%SEC%INVENTORY'
                and quality='PASS' order by source,raw_ref""").fetchall()
    pools=defaultdict(list)
    for name,ref in refs:
        payload=json.loads(gzip.decompress((SRC/ref).read_bytes()))["payload"]
        facts=decode(payload["companyfacts"])
        sub=decode(payload["submissions"])
        assert int(facts["cik"])==int(sub["cik"])
        links=[sub["filings"]["recent"]]+[decode(v) for k,v in payload.items() if k.endswith(".json")]
        fields=["accessionNumber","reportDate","form","filingDate","acceptanceDateTime"]
        filings=pd.concat([pd.DataFrame({k:v[k] for k in fields}) for v in links]).drop_duplicates()
        z=filings[filings.form.isin(["10-Q","10-K"])].set_index("accessionNumber")
        assert z.index.is_unique
        h=hashlib.sha256(json.dumps(sorted(v["sha256"] for v in payload.values())).encode()).hexdigest()
        pools[name.split("_")[-1].upper()].append(((len(z),filings.filingDate.max(),h),z,facts))
    assert len(pools)==7
    for name,g in pools.items():
        yield name,*max(g,key=lambda t:t[0])
def extract():
    rows=[]
    profiles=[]
    us=prices["SOXX"].index
    for name,tag,filings,facts in sources():
        a=pd.DataFrame(facts["facts"]["us-gaap"][TAG]["units"]["USD"])
        a=a[a.form.isin(["10-Q","10-K"])].copy()
        a["length"]=(pd.to_datetime(a.end)-pd.to_datetime(a.start)).dt.days+1
        choices=Counter()
        for id,g in a.groupby("accn"):
            if id not in filings.index:
                choices["no_link"]+=1
                continue
            rec=filings.loc[id]
            assert g.form.eq(rec.form).all() and g.filed.eq(rec.filingDate).all()
            if g.fp.nunique()!=1 or g.fp.iloc[0] not in WINDOW:
                choices["period"]+=1
                continue
            fp=g.fp.iloc[0]
            lo,hi=WINDOW[fp]
            h=g[g.length.between(lo,hi)][["start","end","val","length"]].drop_duplicates()
            cur=h[h.end==rec.reportDate]
            if len(cur)!=1:
                choices["current_missing_or_ambiguous"]+=1
                continue
            c=cur.iloc[0]
            prior=h[(pd.Timestamp(c.end)-pd.to_datetime(h.end)).dt.days.between(350,380)&(h.length-c.length).abs().le(8)]
            if len(prior)!=1 or min(c.val,prior.iloc[0].val)<=0:
                choices["prior_or_nonpositive"]+=1
                continue
            accepted=pd.to_datetime(rec.acceptanceDateTime,utc=True,errors="coerce")
            if pd.isna(accepted):
                choices["missing_time"]+=1
                continue
            known=max(accepted.tz_localize(None).normalize(),pd.Timestamp(rec.filingDate))
            ix=us.searchsorted(known,side="right")
            if known<us[0] or ix+2>=len(us):
                choices["outside"]+=1
                continue
            assert pd.Timestamp(c.end)<=known
            x=np.log(c.val/prior.iloc[0].val)
            rows.append(dict(symbol=name,accession=id,period=fp,reported=c.end,filed=rec.filingDate,
                accepted=accepted.isoformat(),origin=us[ix+2],x=x))
            choices["accepted"]+=1
        assert sum(choices.values())==a.accn.nunique()
        profiles.append(dict(symbol=name,links=tag[0],latest_archive_filing=tag[1],input_hash=tag[2],**choices))
    z=pd.DataFrame(rows).sort_values(["origin","symbol"])
    assert not z.duplicated(["symbol","origin"]).any()
    return z,pd.DataFrame(profiles).fillna(0)
if __name__=="__main__":
    Path("r64").mkdir(exist_ok=True)
    z,p=extract()
    write(p,"r64/coverage.csv")
    write(z.drop(columns="x").assign(increase=z.x.gt(0)),"r64/releases.csv")
    z.to_csv(".local/r64.csv",lineterminator="\n",index=False)
    print(p.drop(columns="input_hash").to_string(index=False))
    print(pd.crosstab(z.symbol, np.sign(z.x)))
