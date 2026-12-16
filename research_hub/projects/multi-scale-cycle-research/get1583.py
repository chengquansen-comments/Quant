"""Official availability calendars for USD oil assessments. Cache only in local storage."""
from get1331 import pd,Path,hashlib,urlopen,ThreadPoolExecutor,time,re,io
root=Path(".local/crude1583")
series=["DCOILBRENTEU","DCOILWTICO"]
def daylist(k):
    url="https://alfred.stlouisfed.org/series/downloaddata?seid="+k
    file=root/(k+".html")
    if not file.exists():
        with urlopen(url,timeout=45) as f:b=f.read()
        assert b"form_selected_vintage_dates" in b
        file.write_bytes(b)
    return sorted(set(u for u in re.findall(r'<option value="(\d{4}-\d\d-\d\d)">',file.read_text(encoding="utf8")) if u<="2026-12-15"))
if __name__=="__main__":
    root.mkdir(exist_ok=True)
    for k in series:
        try:
            a=daylist(k);print(k,len(a),a[:3],a[-4:])
        except Exception as e:print(k,e)
