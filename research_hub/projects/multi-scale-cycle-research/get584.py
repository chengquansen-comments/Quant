from get485 import root,links,get
from concurrent.futures import ThreadPoolExecutor
parts="rcon rcond rconnd rcons rinvbf rinvresid rex rimp rg".split()
def fetch(name):
    hrefs=links(name)
    files=[(file,u) for file,u in hrefs.items() if "qvqd" in file.lower()]
    if len(files)!=1:return [name,list(hrefs)]
    file,url=files[0]
    b=get(url,root/file)
    return [name,file,len(b or [])]
if __name__=="__main__":
    with ThreadPoolExecutor(2) as pool:
        for s in pool.map(fetch,parts):print(s,flush=True)
