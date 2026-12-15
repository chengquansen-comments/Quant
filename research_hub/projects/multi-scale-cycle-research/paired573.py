"""Descriptive same-twelve-month stock and model discount exposure. No use as predictor."""
from rates497 import curve,pd,np,out
from long436 import assets
from dating565 import data
from monthly441 import panel
def main():
    slope=(data("GS10")-data("TB3MS")).shift(2)
    a=curve()
    excess=10*a.ACMY10-9*a.ACMY09.shift(-12)-a.ACMY01
    x=assets().market.rolling(12).sum().shift(-12)*100
    z=pd.DataFrame(dict(slope=slope,equity=x,bond_over_one=excess,
         equity_over_one=x-a.ACMY01)).loc["1964-07":"2025-10"].dropna()
    early=panel()
    rows=[]
    for name,q in [("all",z),("archived",z.drop(columns="slope").join(early[["slope"]]).dropna())]:
        for sign,g in q.groupby(np.sign(q.slope.round(8))):
            r=g.equity_over_one-g.bond_over_one
            rows.append(dict(sample=name,sign=sign,n=len(g),corr=g.equity.corr(g.bond_over_one),
              both_negative=((g.equity_over_one<0)&(g.bond_over_one<0)).sum(),market_outperforms=r.gt(0).sum(),
              median_spread=r.median(),mean_spread=r.mean()))
    out(pd.DataFrame(rows),"r573/paired.csv")
if __name__=="__main__":main()
