from pathlib import Path
import urllib.request,json
folder=Path(".local/auction260")
url="https://api.fiscaldata.treasury.gov/services/api/fiscal_service/v1/accounting/od/auctions_query"
fields="cusip,record_date,security_type,security_term,original_security_term,auction_date,issue_date,announcemt_date,closing_time_comp,bid_to_cover_ratio,comp_accepted,direct_bidder_accepted,indirect_bidder_accepted,primary_dealer_accepted,inflation_index_security,floating_rate"
def link(y):
    stop=min(f"{y+1}-12-31","2026-10-21")
    return url+f"?fields={fields}&filter=auction_date:gte:{y}-01-01,auction_date:lte:{stop}&sort=auction_date,cusip&page%5Bsize%5D=5000"
years=range(2010,2027,2)
if __name__=="__main__":
    folder.mkdir(exist_ok=True)
    for y in years:
        f=folder/f"{y}.json"
        if not f.exists():
            with urllib.request.urlopen(link(y),timeout=28) as r:
                x=json.load(r)
            assert x["meta"]["total-count"]==len(x["data"])>0
            f.write_bytes(json.dumps(x["data"],sort_keys=True,separators=(",",":")).encode())
        print(y,len(json.loads(f.read_bytes())),flush=True)
