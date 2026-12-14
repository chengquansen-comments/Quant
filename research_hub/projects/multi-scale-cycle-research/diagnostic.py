"""Post-selection diagnostic only. No refit and no claims of new alpha."""
from pathlib import Path
import pandas as pd

def diagnostic():
    rows=[]
    for symbol in ["SOXX","SMH","SOXS"]:
        prefix="r08" if symbol=="SOXS" else "r04"
        z=pd.read_csv(f".local/{prefix}-{symbol}.csv",parse_dates=[0],index_col=0)
        for label,sub in [("all",z),*z.groupby(z.index.year)]:
            loss=sub[["B","Down","X","U"]].sub(sub.y,axis=0).pow(2).mean()
            rows.append(dict(asset=symbol,period=str(label),n=len(sub),event=sub.y.mean(),mean_down=sub.Down.mean(),
                down_vs_B=1-loss.Down/loss.B,down_vs_U=1-loss.Down/loss.U,down_vs_X=1-loss.Down/loss.X))
    table=pd.DataFrame(rows)
    Path("r09").mkdir(exist_ok=True)
    table.to_csv("r09/attribution.csv",index=False,lineterminator="\n",float_format="%.9g")
    print(table.to_string(index=False))

if __name__=="__main__":
    diagnostic()
