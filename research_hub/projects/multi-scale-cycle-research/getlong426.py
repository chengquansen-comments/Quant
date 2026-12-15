"""Public US vintage and factor research archives, local use only."""
from getspf426 import get,root,html,re
routes={
"fred.html":"https://www.stlouisfed.org/research/economists/mccracken/fred-databases",
"ff5.zip":"https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/F-F_Research_Data_5_Factors_2x3_CSV.zip",
"ff49.zip":"https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/49_Industry_Portfolios_CSV.zip"}
if __name__=="__main__":
    import urllib.request,zipfile,io
    for name,url in routes.items():
        p=root/name
        if name.endswith("html"):
            s=get(url,p)
            if s:print([html.unescape(x) for x in re.findall('href="([^"]+)"',s.decode()) if ".zip" in x.lower() or "-md" in x.lower()][:14],flush=True)
            continue
        if p.exists():continue
        for attempt in range(3):
            try:
                raw=urllib.request.urlopen(url,timeout=25).read()
                z=zipfile.ZipFile(io.BytesIO(raw))
                assert z.testzip() is None and len(z.namelist())==1
                print(name,z.namelist(),len(raw),flush=True)
                p.write_bytes(raw)
                break
            except Exception as e:print(str(e)[:80],flush=True)
