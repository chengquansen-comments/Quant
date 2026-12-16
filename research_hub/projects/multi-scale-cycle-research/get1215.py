"""ECB euro reference fixings. Do not treat as transactions."""
import io,urllib.request,zipfile,hashlib
from pathlib import Path
path=Path(".local/eurofx1215.zip")
url="https://www.ecb.europa.eu/stats/eurofxref/eurofxref-hist.zip"
if __name__=="__main__":
    if not path.exists():
        with urllib.request.urlopen(url,timeout=30) as page:r=page.read(16000000)
        with zipfile.ZipFile(io.BytesIO(r)) as z:assert z.testzip() is None and len(z.namelist())==1
        path.write_bytes(r)
    with zipfile.ZipFile(path) as z:
        raw=z.read(z.namelist()[0])
        print(hashlib.sha256(path.read_bytes()).hexdigest(),z.namelist(),raw[:112],raw.splitlines()[1][:45])
