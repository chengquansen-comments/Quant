"""FH-K-ZT accounting rerun. Identical strategy family; bind the missing audit module."""
from pathlib import Path
import json
from tools.soxs_template import fh_k_standardized as original

r=original.r
OUT=original.OUT.with_name("fh-k-standardized-r1_20261225")
def protocol():
    spec=original.protocol()
    frozen=json.loads((original.OUT/"protocol.json").read_bytes())
    assert r.clean(spec)==frozen
    return dict(spec,audit_revision="1.0.1",
        correction="Bind previously missing audit namespace a for selection comparison. Unchanged hypothesis, strategy versions, code and windows. Rerun every path.",
        first_protocol=r.parent.sha(original.OUT/"protocol.json"),failure=r.parent.sha(original.OUT/"failed_run.json"),
        audit_source=r.parent.sha(Path(__file__)))

def verify_same():
    for item in original.OUT.iterdir():
        if item.suffix in (".npz",".csv"):
            assert r.parent.sha(item)==r.parent.sha(OUT/item.name),item.name
    print("identical",r.parent.verify(OUT))

def main():
    clone=original.clone
    save=clone(r.write_csv,ROOT=OUT)
    patch=dict(OUT=OUT,save=save,protocol=protocol,__file__=__file__,
            fit=clone(original.fit,OUT=OUT),matrix=clone(original.matrix,OUT=OUT,save=save),
            selection=clone(original.selection,a=original.x.a))
    clone(original.run,**patch)()
    verify_same()

if __name__=="__main__":
    main()
