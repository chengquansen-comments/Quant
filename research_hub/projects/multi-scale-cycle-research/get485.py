"""Official Philadelphia real-time monthly releases, local archival copies only."""
from getspf426 import root,get,html,re
from pathlib import Path
site="https://www.philadelphiafed.org"
def links(k):
    p=root/f"{k}.html"
    b=get(site+"/surveys-and-data/real-time-data-research/"+k,p)
    if not b:return {}
    return {url.split("?")[0].split("/")[-1]:site+html.unescape(url) for url in re.findall('href="(/[^"]+xlsx[^"]*)"',b.decode())}
if __name__=="__main__":
    for k in ["pcpi","pcpix","ipt","pce","cpi"]:
        for name,url in links(k).items():
            print(k,name,flush=True)
            if 'mvmd' in name.lower() or 'first_second' in name.lower() or k=='pcpi':
                b=get(url,root/name)
                print(len(b or []),flush=True)
