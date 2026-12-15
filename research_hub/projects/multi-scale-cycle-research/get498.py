from getspf426 import root
import urllib.request,time,zipfile,io
p=root/"daily498.zip"
url="https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/F-F_Research_Data_Factors_daily_CSV.zip"
if __name__=="__main__" and not p.exists():
    for i in range(3):
        try:
            raw=urllib.request.urlopen(url,timeout=30).read()
            z=zipfile.ZipFile(io.BytesIO(raw))
            assert z.testzip() is None and len(z.namelist())==1
            p.write_bytes(raw)
            print(len(raw),z.namelist())
            break
        except Exception as e:print(e,flush=True);time.sleep(.5)
