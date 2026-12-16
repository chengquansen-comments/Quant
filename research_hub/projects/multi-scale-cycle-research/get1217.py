"""Public announcement calendars for matching, not real-time surprises."""
from getspf426 import get,root
url="https://www.ecb.europa.eu/pub/pdf/annex/Dataset_EA-MPD.xlsx"
path=root/"Dataset_EA-MPD.xlsx"
if __name__=="__main__":
    r=get(url,path)
    if r:print(len(r))
