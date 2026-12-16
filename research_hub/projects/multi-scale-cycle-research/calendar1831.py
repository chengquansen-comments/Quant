from get1817 import fetch,ThreadPoolExecutor,pd,out,root
from bulletin1828 import feed
def get(year):
    return fetch(("bulletin/fred"+str(year)[2:]+".html","https://fred.stlouisfed.org/releases/calendar?rid=219&y="+str(year)))
if __name__=="__main__":
    with ThreadPoolExecutor(2) as p:
        rows=list(p.map(get,range(2011,2027)))
    out(pd.DataFrame(rows),feed/"calendar.csv")
    print(pd.DataFrame(rows).groupby("status").size())
