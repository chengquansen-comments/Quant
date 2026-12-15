"""Collect date-bearing State Council reproductions. Never reinterpret repost dates as original issue dates."""
from get790 import root,urlopen,Path,re,csv,time,hashlib,ThreadPoolExecutor
folder=root/"mirror"
folder.mkdir(exist_ok=True)
def listing():
    links={}
    for p in [root/"extra_urls.csv",root/"further_urls.csv"]:
        if not p.exists():continue
        for r in csv.DictReader(p.open(encoding="utf-8-sig")):
            if not re.fullmatch(r"https://app.www.gov.cn/govdata/gov/\d{6}/\d{2}/\d+/article.html",r["url"]):raise ValueError(r)
            links[r["key"]]=r["url"]
    return links
def fetch(item):
    k,u=item
    p=folder/(k+".html")
    try:
        if not p.exists():
            b=urlopen(u,timeout=22).read()
            if b"<title>" not in b:return "format"
            p.write_bytes(b)
            time.sleep(.45)
        if k.endswith("PMI"):
            s=p.read_text(encoding="utf8")
            for j,link in enumerate(re.findall('<img src="(https://app.www.gov.cn/govdata/gov/[^"]*picture_[^"]+)"',s)[:3]):
                if any(p.with_suffix(f".{j}."+ext).exists() for ext in ["jpg","png"]):continue
                b=urlopen(link,timeout=20).read()
                ext="png" if b.startswith(b"\x89PNG") else "jpg" if b.startswith(b"\xff\xd8") else None
                if ext is None:continue
                p.with_suffix(f".{j}."+ext).write_bytes(b)
                time.sleep(.45)
        return "ok"
    except Exception as e:return str(getattr(e,"code",type(e).__name__))
def collect():
    items=listing()
    with ThreadPoolExecutor(2) as pool:
        for k,status in zip(items,pool.map(fetch,items.items())):
            if status!="ok":print(k,status,flush=True)
    print("URLs",len(items))
if __name__=="__main__":collect()
