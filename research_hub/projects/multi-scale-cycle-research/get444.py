"""Survey disagreement and contraction probability archives."""
from getspf426 import root,get,html,re
def links():
    for k in ["rgdp","pgdp","recess"]:
        host="https://www.philadelphiafed.org"
        page=get(host+"/surveys-and-data/"+k,root/(k+".html"))
        if not page:continue
        urls=[html.unescape(x) for x in re.findall('href="([^"]+xlsx[^"]*)"',page.decode())]
        for u in urls:
            nm=u.split("?")[0].split("/")[-1]
            if "Dispersion" in nm or k=="recess" and "Individual" not in nm:
                yield nm,host+u if u.startswith("/") else u
if __name__=="__main__":
    for nm,u in links():
        b=get(u,root/nm)
        print(nm,len(b or []),flush=True)
