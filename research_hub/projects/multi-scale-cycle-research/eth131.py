from tff130 import pd,fields,Path,json,urllib

def raw():
    p=Path(".local/eth131.json")
    if not p.exists():
        args={"$select":",".join(fields),"$where":"cftc_contract_market_code='146021' AND report_date_as_yyyy_mm_dd >= '2026-01-01T00:00:00' AND report_date_as_yyyy_mm_dd < '2026-10-22T00:00:00'",
            "$limit":5000,"$order":"report_date_as_yyyy_mm_dd"}
        url="https://publicreporting.cftc.gov/resource/gpe5-46if.json?"+urllib.parse.urlencode(args)
        b=urllib.request.urlopen(url,timeout=30).read()
        assert 0<len(json.loads(b))<5000
        p.write_bytes(b)
    a=pd.DataFrame(json.loads(p.read_bytes()))
    a["observed"]=pd.to_datetime(a[fields[0]])
    for col in fields[3:]:
        a[col]=pd.to_numeric(a[col])
    return a
if __name__=="__main__":
    a=raw()
    print(a.observed.min(),a.observed.max(),a.observed.dt.dayofweek.value_counts())
