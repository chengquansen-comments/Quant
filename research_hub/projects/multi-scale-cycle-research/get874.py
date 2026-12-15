"""Official NY Fed press directory and public SCE releases. No survey microdata."""
from pathlib import Path
from urllib.request import urlopen
from concurrent.futures import ThreadPoolExecutor
import re,html,hashlib,time
root=Path(".local/sce874")
site="https://www.newyorkfed.org"
book=root/"frbny-sce-data.xlsx"
book_url=site+"/medialibrary/interactives/sce/sce/downloads/data/frbny-sce-data.xlsx"
def directory():
    s=(root/"press.raw").read_text(encoding="utf8")
    rows=[]
    for row in re.findall(r'<tr\b.*?</tr>',s,re.S):
        a=re.search(r'<a href="(/newsevents/news/research/(?:201[3-9]|202[0-6])/[^"]+)" class="paraHeader">(.*?)</a>',row,re.S)
        if not a:continue
        clean=re.sub(r"\s+"," ",html.unescape(re.sub("<[^>]*>","",row))).strip()
        if not re.search(r"expect|inflation|financial situation|household finance|unemployment|income|delinquen|consumer",clean,re.I):continue
        m=re.match(r"([A-Za-z.]+ \d{1,2}, 20\d\d) (.+)",clean)
        assert m,clean[:80]
        rows.append((m[1],site+a[1],m[2]))
    # Listing gap: individual April survey explicitly dated May 14, 2018.
    extra=site+"/newsevents/news/research/2018/an180514"
    if not any(row[1]==extra for row in rows):rows.append(("May 14, 2018",extra,"April Survey of Consumer Expectations Shows Rising Inflation Expectations"))
    return rows
def name(u):return root/(hashlib.sha256(u.encode()).hexdigest()[:14]+".html")
def collect(item):
    date,u,title=item
    p=name(u)
    if p.exists():return "ok"
    try:
        with urlopen(u,timeout=22) as response:s=response.read()
        time.sleep(.55)
        if b"<title>" not in s:return "format"
        p.write_bytes(s)
        return "ok"
    except Exception as e:return str(getattr(e,"code",type(e).__name__))
def run():
    root.mkdir(exist_ok=True)
    for p,u in [(root/"press.raw",site+"/press/"),(book,book_url)]:
        if not p.exists():p.write_bytes(urlopen(u,timeout=30).read())
    rows=directory()
    print(len(rows),flush=True)
    with ThreadPoolExecutor(2) as pool:
        for j,v in enumerate(pool.map(collect,rows)):
            if v!="ok" or j%25==0:print(j,v,flush=True)
if __name__=="__main__":run()
