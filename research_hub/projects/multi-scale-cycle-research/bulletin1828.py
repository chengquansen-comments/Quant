"""Public announcement archive paginated the same way as the Chicago Fed release list."""
from get1817 import root,pd,out,hashlib,json,time,re,urlopen
from urllib.request import Request
feed=root/"bulletin"
def fetch():
    feed.mkdir(exist_ok=True)
    s=(root/"past-releases.html").read_text(encoding="utf8")
    category=re.search("catId: '([A-Z0-9-]+)'",s).group(1)
    u="https://www.chicagofed.org/forms/NewsFeed/Index?categoryIds="+category
    for i in range(1,45):
        url=u+"&page="+str(i)
        dst=feed/f"page{i}.json"
        if not dst.exists():
            with urlopen(Request(url,headers={"Content-Type":"application/json"},method="POST"),timeout=48) as f:b=f.read()
            assert isinstance(json.loads(b),list)
            dst.write_bytes(b);time.sleep(1)
        rows=json.loads(dst.read_bytes())
        if not rows:break
        print(i,rows[0]["Date"],rows[-1]["Date"],flush=True)
        if rows[-1]["Date"]<"20010101":break
if __name__=="__main__":fetch()
