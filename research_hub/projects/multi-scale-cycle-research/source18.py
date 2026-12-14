from pathlib import Path
import hashlib, json, duckdb
def connect(*names):
    p=Path("H:/Quant/data/local/data_center")
    data=(p/"normalized/manifest.json").read_bytes()
    assert hashlib.sha256(data).hexdigest()==json.loads(Path("snapshot.json").read_bytes())["manifest_sha256"]
    d=duckdb.connect(config={"threads":3})
    for name in names:
        d.read_parquet([str(p/x) for x in json.loads(data)["files"][name]]).create_view(name)
    return d
