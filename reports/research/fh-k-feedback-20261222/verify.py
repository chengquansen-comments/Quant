"""Offline integrity and arithmetic verification for the published evidence. Python 3.10+."""
from hashlib import sha256
from pathlib import Path
from statistics import mean
import json
import math
import zipfile

ROOT = Path(__file__).resolve().parent
BASKET = ["SPY", "QQQ", "SOXX", "GLD", "SLV"]


def close(left,right):
    assert math.isclose(left,right,rel_tol=1e-10,abs_tol=1e-9),(left,right)


def main():
    with zipfile.ZipFile(ROOT/"evidence.zip") as z:
        def read(run,name):
            return json.loads(z.read("fh-k-"+run+"_20261222/"+name+".json"))
        for run in ["marginal","identification","regimes","regime-audit","state-bounds"]:
            summary = read(run,"results")
            folder = "fh-k-"+run+"_20261222/"
            digests = dict(summary["artifacts_sha256"])
            digests["protocol.json"]=summary["protocol_sha256"]
            for file,expected in digests.items():
                assert sha256(z.read(folder+file)).hexdigest()==expected
            source = "fh_k_"+run.replace("-","_")+".py"
            assert sha256((ROOT/"code"/source).read_bytes()).hexdigest()==summary["audit_code"]
        states=read("regimes","states")
        pooled=read("regimes","pooled")
        def label(r):
            return (r["group"],r["level"],r["window"],r["side"],r["horizon"])
        all_rows={(s["asset"],label(s)):s for s in states}
        indexed={label(s):s for s in pooled}
        for k,cell in indexed.items():
            subset=[all_rows[asset,k] for asset in BASKET]
            assert cell["n"]==sum(d["n"] for d in subset)
            assert cell["min_nonoverlap"]==min(d["nonoverlap"] for d in subset)
            assert cell["supported"]==sum(d["enough"] for d in subset)
            for field in ("reversal_bp","flat_reversal_bp","main_upK_bp","main_downK_bp",
                          "stress_upK_bp","stress_downK_bp","reversal_rate"):
                close(cell[field],mean(row[field] for row in subset))
        predictions=read("state-bounds","results")["results"]["cells"]
        for r in predictions:
            pooled_cell=indexed[r["group"],r["level"],"review",r["side"],5]
            expected={"higher":pooled_cell["stress_upK_bp"],"lower":pooled_cell["stress_downK_bp"],
                      "amplitude":pooled_cell["reversal_bp"]-pooled_cell["flat_reversal_bp"]}[r["kind"]]
            close(r["bp"],expected)
        assert len(predictions)==717
        assert not any(s["low_bp"]>0 for s in predictions)
        corrections=read("regimes","joint")
        assert len(corrections)==66 and min(x["adjusted_p"] for x in corrections)>.05
        for record in read("marginal","impulses")["rows"]:
            close(record["same_side_direction_bp"]+record["excess_size_bp"],record["raw_contrarian_edge_bp"])
        ident=read("identification","results")["results"]
        for short in ident["soxs"]:
            assert short["max_gradient_error"]<1e-7
            for arm in read("marginal","semi-"+short["cost"])["pairs"]:
                close(sum(arm["parts"].values()),arm["net_log"])
        for item in ident["metals"]:
            metal=read("marginal","metal-"+item["cost"])
            assert item["matched"]["max_intended_gap"]<1e-12
            close(sum(metal["full_vs_zero"]["components"].values()),item["original"]["net_log"])
            for name in ("original","matched"):
                close(sum(item[name]["events"]),item[name]["net_log"])
            assert item["original"]["net_log"]>0>item["matched"]["net_log"]
        print("Verified 5 runs, %d state cells, %d pooled cells, %d simultaneous bounds." %
              (len(states),len(pooled),len(predictions)))
        print("No live portfolio, account data or private market files required for this audit.")
        print("Raw-price recomputation requires the local frozen archive and parent engines.")


if __name__=="__main__":
    main()
