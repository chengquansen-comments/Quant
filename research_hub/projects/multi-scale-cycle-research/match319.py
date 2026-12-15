from check319 import pd,Path,np,write
def match():
    x,y=[pd.read_csv(".local/"+k+"319.csv",index_col="day",parse_dates=["day"]) for k in ["r","review"]]
    assert x.index.equals(y.index) and x.index.is_unique and len(x)==84
    error=(x[y.columns]-y).abs()
    assert np.isfinite(error.to_numpy()).all() and error.max().max()<1e-12
    b=error.groupby(error.index.year).max().rename_axis("year").reset_index()
    write(b,"r319/reconciliation.csv")
    print(error.max().max())
if __name__=="__main__":match()
