"""Download official US real-time housing starts once. Offline replay in housing710.py."""
import urllib.request,hashlib
from pathlib import Path
from update import read,put
root=Path(".local/starts704")
url="https://www.philadelphiafed.org/-/media/FRBP/Assets/Surveys-And-Data/real-time-data/data-files/xlsx/"
files={"hstartsMvMd.xlsx":"6C1FAF79B72762F58407ECA0F1AC9244","hstarts_first_second_third.xlsx":"8E21C713F0C1B83D15D85BB45139CF32"}
def sources(download=False):
    root.mkdir(exist_ok=True)
    index={}
    for name,tag in files.items():
        u=url+name+"?sc_lang=en&hash="+tag
        path=root/name
        if download and not path.exists():
            body=urllib.request.urlopen(u,timeout=35).read()
            assert body.startswith(b"PK")
            path.write_bytes(body)
        index[name]=dict(url=u,sha256=hashlib.sha256(path.read_bytes()).hexdigest())
    p=Path("r704/inputs.json")
    if download and not p.exists():
        p.parent.mkdir(exist_ok=True)
        put(p,index)
    assert read(p)==index
if __name__=="__main__":sources(True)
