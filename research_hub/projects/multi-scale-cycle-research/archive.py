from screen import *
import duckdb
def coverage(root):
    manifest=Path(root)/"normalized/manifest.json"
    assert hashlib.sha256(manifest.read_bytes()).hexdigest()==json.loads(Path("snapshot.json").read_bytes())["manifest_sha256"]
    db=duckdb.connect(config={"threads":3})
    db.read_parquet([str(Path(root)/s.replace(chr(92),"/")) for s in json.loads(manifest.read_bytes())["files"]["observations"]]).create_view("obs")
    table=db.sql("""select source,visibility,count(distinct observation_time) AS obs_months,count(distinct vintage_start) version_dates,
        count(distinct published_at) publication_times,count(distinct raw_ref) raw_files,
        min(epoch_ms(published_at)) first_release_utc,max(epoch_ms(published_at)) last_release_utc
        from obs where series='HH2027__WSTS_WORLD_MONTHLY' and quality='PASS' group by all order by source,visibility""").df()
    Path("r15").mkdir(exist_ok=True)
    print(table.to_string(index=False))
    table.to_csv("r15/wsts.csv",index=False,lineterminator="\n")

if __name__=="__main__":
    p=Path(sys.argv[1])/"soxs_template/macro_credit_probe/public_archive_20261029/wayback_BAMLH0A0HYM2_20251104.csv"
    assert hashlib.sha256(p.read_bytes()).hexdigest()=="d8506703bd3464bfdad7c56d3b4383ddb542c6897df5cceea7ae6331b0b43b49"
    data=pd.read_csv(p,parse_dates=[0],index_col=0,na_values=["."])
    s=ordered(data.iloc[:,0].dropna())
    first=first_release("BAMLH0A0HYM2").value
    matched=s.index.intersection(first.index)
    Path("r13").mkdir(exist_ok=True)
    info=dict(first=str(s.index.min().date()),end=str(s.index.max().date()),n=len(s),overlap=len(matched),
              different=int((s.loc[matched]!=first.loc[matched]).sum()),proxy_only=True)
    print(info)
    Path("r13/coverage.json").write_text(json.dumps(info,indent=2)+"\n")
    delta=s.diff(21)
    delta.index+=3*day
    us=align(delta,prices["SOXX"].index)
    run(dict(hy_btc=("BTCUSDT",align(delta,prices["BTCUSDT"].index)),hy_soxx=("SOXX",us),
        fragile=("SOXX",us.clip(lower=0)*np.log(prices["SOXX"]).diff(21).clip(lower=0))),"r14")
    coverage(Path(sys.argv[1])/"data_center")

