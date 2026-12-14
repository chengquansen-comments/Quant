from get270 import cache,pd,pull,ThreadPoolExecutor
def files():
    periods=[str(m) for m in pd.period_range("2024-01","2026-11",freq="M")]+[f"2026-12-{i:02}" for i in range(1,13)]
    for m in periods:yield "ETHBTC",m,cache/f"ETHBTC-5m-{m}.zip"
if __name__=="__main__":
    cache.mkdir(exist_ok=True)
    with ThreadPoolExecutor(2) as pool:ok=list(pool.map(pull,files()))
    print(sum(ok),len(ok))
