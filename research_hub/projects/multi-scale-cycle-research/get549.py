from pathlib import Path
from urllib.request import urlopen
import time
urls={"pmi":"https://www.stats.gov.cn/sj/zxfb/202611/t20261130_1965955.html",
      "ppi":"https://www.stats.gov.cn/sj/zxfb/202612/t20261209_1966049.html",
      "money":"https://jrjgj.suzhou.gov.cn/szdfjr/jrsx/202612/4ab7d6747b994d998624dbcced978195.shtml",
      "xinhua":"https://www1.xinhuanet.com/fortune/20261214/02d5779c60e8400aa1fd0c8cde4eb8c9/c.html"}
def file(k):return Path(".local",k+"549.html")
if __name__=="__main__":
    for k,u in urls.items():
        if file(k).is_file():continue
        for j in range(2):
            try:
                raw=urlopen(u,timeout=18).read(2000000)
                assert len(raw)>4000
                if "2026" not in raw.decode("utf8",errors="ignore"):raise ValueError("unexpected page")
                file(k).write_bytes(raw)
                print(k,len(raw),flush=True);break
            except Exception as e:print(k,str(e)[:75],flush=True);time.sleep(1)
