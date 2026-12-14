from get270 import ThreadPoolExecutor,cache,pd,pull,Path
def files():
    for m in pd.period_range("2020-01","2023-12",freq="M"):
        for k in ["BTCUSDT","ETHUSDT","ETHBTC"]:
            yield k,str(m),cache/f"{k}-5m-{m}.zip"
if __name__=="__main__":
    cache.mkdir(exist_ok=True)
    with ThreadPoolExecutor(3) as pool:ok=list(pool.map(pull,files()))
    print(sum(ok),len(ok))
