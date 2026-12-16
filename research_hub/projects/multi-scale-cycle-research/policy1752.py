"""Extend the change-only ECB schedule with the official no-change release and publication archive."""
from mir1748 import root,fetch,urlopen,hashlib,re
links={"policy-2026.html":"https://www.ecb.europa.eu/press/govcdec/mopo/2026/html/index_include.en.html",
       "October-policy.html":"https://www.ecb.europa.eu/press/pr/date/2026/html/ecb.mp261029~9a493adf17.en.html",
       "policy-index.html":"https://www.ecb.europa.eu/press/govcdec/mopo/html/index.en.html"}
def evidence():
    from html1682 import clean
    from update import read,put
    from pathlib import Path
    raw={k:(root/k).read_bytes() for k in links}
    assert b"../2026/html/index_include.en.html" in raw["policy-index.html"]
    dates=re.findall('<dt isoDate="([^"]+)"',raw["policy-2026.html"].decode("utf8"))
    assert dates[0]=="2026-10-29" and dates[1]=="2026-09-10"
    assert "remain unchanged at 2.50%" in clean(raw["October-policy.html"].decode("utf8"))
    data={k:dict(url=link,sha256=hashlib.sha256(raw[k]).hexdigest()) for k,link in links.items()}
    dst=Path("r1752/receipt.json")
    if dst.exists():assert read(dst)==data
    else:put(dst,data)
    return "2026-12-15"
if __name__=="__main__":
    if not (root/"policy-2026.html").exists():
        with urlopen(links["policy-2026.html"],timeout=50) as r:b=r.read(2000000)
        assert b"9a493adf17" in b
        (root/"policy-2026.html").write_bytes(b)
    for k,url in links.items():print(k,fetch(k,url))
