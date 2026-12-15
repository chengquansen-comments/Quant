"""Supplemental as-of audit of November releases. No insertion into the R548 sample."""
from get549 import urls,file
from china548 import html,re,pd,Path,hashlib,amount,json
from update import put
def extract(k):
    raw=file(k).read_bytes()
    t=raw.decode("utf8")
    dates=set(re.findall(r'2026[-/]\d\d[-/]\d\d[ T]+\d\d:\d\d(?::\d\d)?',t))
    assert len(dates)==1
    stamp=pd.Timestamp(dates.pop())
    known=stamp.normalize()+pd.Timedelta(days=3)
    b=re.sub(r"\s+","",html.unescape(re.sub("<[^>]*>","",t)))
    meta=dict(url=urls[k],sha256=hashlib.sha256(raw).hexdigest(),released_cn=str(stamp),
              eligible_cn=str(known),eligible_at_cut=bool(known<=pd.Timestamp("2026-12-16")))
    return b,meta
def main():
    x={}
    for k in ["pmi","ppi","xinhua"]:
        text,row=extract(k)
        if k=="pmi":
            assert "2026年11月" in text and "制造业" in text
            row["new_order"]=float(re.search(r"新订单指数为([\d.]+)%",text)[1])
        elif k=="ppi":
            assert "2026年11月份" in text
            t=re.search(r"全国工业生产者出厂价格同比上涨([\d.]+)%，环比下降([\d.]+)%",text)
            row.update(ppi_yoy=float(t[1]),ppi_mom=-float(t[2]))
        else:
            assert "2026年前十一个月" in text
            m=re.search(r"11月末，广义货币[（(]M2[）)]余额([\d.]+)万亿元，同比增长([\d.]+)%",text)
            total=re.search(r"前十一个月社会融资规模增量累计为([\d.]+)万亿元，比上年同期少([\d.]+)万亿元",text)
            gov=re.search(r"政府债券净融资([\d.]+)万亿元，同比少([\d.]+)亿元",text)
            row.update(m2=float(m[1]),m2_yoy=float(m[2]),tsf=round(float(total[1])*10000),
                        gov=round(float(gov[1])*10000),total_yoy=-round(float(total[2])*10000),gov_yoy=-float(gov[2]))
            row["residual_yoy"]=row["total_yoy"]-row["gov_yoy"]
        x[k]=row
    assert x["pmi"]["eligible_at_cut"] and x["ppi"]["eligible_at_cut"] and not x["xinhua"]["eligible_at_cut"]
    p=Path("r549/supplement.json")
    p.parent.mkdir(exist_ok=True)
    if p.exists():assert json.loads(p.read_bytes())==x
    else:put(p,x)
    print(x)
if __name__=="__main__":main()
