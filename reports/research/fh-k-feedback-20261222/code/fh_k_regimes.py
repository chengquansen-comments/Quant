"""FH-K-REGIMES. Offline conditional marginal value of a price-feedback coefficient."""
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from hashlib import sha256
import gzip
import json

import numpy as np
import pandas as pd

from tools.data_center.factor_hub import read_panel
from tools.data_center.storage import atomic_write
from tools.market.jm8_v11 import write_frozen
from tools.soxs_template import backtest_catalog as catalog
from tools.soxs_template import fh_k_marginal as prior
from tools.soxs_template.z3_brkb_correlation import DATA

ROOT = catalog.ROOT / "fh-k-regimes_20261222"
ID = "FH-K-REGIMES@1.0.0"
PRIMARY = ["SPY","QQQ","SOXX","GLD","SLV"]
INSTRUMENTS = PRIMARY + ["SOXS","BTC"]
SPLIT = "2021-10-06"
COSTS = {"main": .001, "stress": .003}
WINDOWS = (5,21,63,252)
PAIRS = ((5,21),(21,63),(63,252))
SEED = 22122026
DRAWS = 3999


def bars(name):
    if name=="BTC":
        q = dict(dataset="crypto_spot",assets=["BTCUSDT"],start="2017-08-17",
                 end="2026-10-20",mode="archive",as_of=1796428800000,
                 decision_clock="utc_close",return_basis="price")
        data = read_panel("data/local/data_center",q)
        panel = data["panel"]
        frame = pd.DataFrame(panel["bars"]["BTCUSDT"],index=[d["day"] for d in panel["sessions"]])
        frame = frame.rename(columns={"quote_volume":"volume"})
        return frame[["open","high","low","close","volume"]].astype(float),data["data_version"]
    content = gzip.decompress((DATA/(name+".json.gz")).read_bytes())
    identity = sha256(content).hexdigest()
    assert identity==json.loads((DATA/"receipts.json").read_bytes())[name]["raw"]
    series = json.loads(content)["chart"]["result"][0]
    dates = [datetime.fromtimestamp(t,timezone.utc).date().isoformat() for t in series["timestamp"]]
    frame = pd.DataFrame(series["indicators"]["quote"][0],index=dates).loc["2015-01-01":"2026-12-10"]
    adjusted = pd.Series(series["indicators"]["adjclose"][0]["adjclose"],index=dates)
    ratio = adjusted.loc[frame.index]/frame.close
    cols = ["open","high","low","close"]
    frame[cols] = frame[cols].mul(ratio,axis=0)
    return frame.astype(float),identity


def safe(a,b):
    return a/b.where(b.abs()>1e-14)


def features(frame, name):
    """All volatility windows terminate on t-1. The completed candle at t sets the side."""
    op,h,l,c,vol = (frame[col] for col in ["open","high","low","close","volume"])
    prev = c.shift()
    flip = -1. if name=="SOXS" else 1.
    r = np.log(c/prev)*flip
    x = flip*(c/prev-1)
    sign = np.sign(x)
    past = r.shift()
    square = past**2
    positive = past.clip(lower=0.)
    negative = (-past).clip(lower=0.)
    out = {}
    for n in WINDOWS:
        up = np.sqrt(positive.pow(2).rolling(n).mean())
        down = np.sqrt(negative.pow(2).rolling(n).mean())
        total = np.hypot(up,down)
        neg_n = (past<0).where(past.notna()).rolling(n).sum()
        pos_n = (past>0).where(past.notna()).rolling(n).sum()
        freq = np.sqrt(safe(neg_n,pos_n))
        rel = safe(down,up)
        jump = safe(negative.pow(2).rolling(n).max(),negative.pow(2).rolling(n).sum())
        out.update({f"vol{n}":total,f"up{n}":up,f"down{n}":down,f"du{n}":rel,
                    f"down_share{n}":safe(down**2,total**2),
                    f"freq{n}":freq, f"severity{n}":safe(rel,freq), f"concentration{n}":jump})
        np.testing.assert_allclose(total**2,square.rolling(n).mean(),atol=1e-13,rtol=1e-10)
        both = (neg_n>0)&(pos_n>0)
        direct = np.sqrt(safe(negative.pow(2).rolling(n).sum()/neg_n,
                              positive.pow(2).rolling(n).sum()/pos_n))
        np.testing.assert_allclose((direct*freq)[both],rel[both],rtol=1e-9,atol=1e-10)
    for s,b in PAIRS:
        for tag,series in (("vol",square),("up",positive**2),("down",negative**2)):
            out[f"{tag}{s}/{b}"] = safe(out[f"{tag}{s}"],out[f"{tag}{b}"])
            previous = np.sqrt(series.shift(s).rolling(b-s).mean())
            out[f"{tag}{s}/prior{b-s}"] = safe(out[f"{tag}{s}"],previous)
        out[f"imbalance_change{s}/{b}"] = out[f"down_share{s}"]-out[f"down_share{b}"]
    sig = out["vol21"]
    net = past.rolling(21).sum()
    direction = safe(net,past.abs().rolling(21).sum())
    ma = np.log(prev/prev.rolling(21).mean())*flip
    tr = pd.concat([h-l,abs(h-prev),abs(l-prev)],axis=1).max(axis=1)
    gap = flip*np.log(op/prev)
    body = flip*np.log(c/op)
    coord = safe(flip*(c*2-h-l),h-l)
    rej = safe((h-np.maximum(op,c)).where(sign*flip>0,np.minimum(op,c)-l),h-l)
    rsi = safe(positive.rolling(14).sum(),past.abs().rolling(14).sum())*100
    macd = prev.ewm(span=12,adjust=False).mean()-prev.ewm(span=26,adjust=False).mean()
    hist = flip*(macd-macd.ewm(span=9,adjust=False).mean())/prev
    out.update({
        "aligned_ER21":sign*direction,"ER21":abs(direction),
        "aligned_MA21":sign*safe(ma,sig),"aligned_RSI14":sign*(rsi-50),
        "aligned_MACD":sign*safe(hist,sig),"AC21":past.rolling(21).corr(past.shift()),
        "aligned_gap":safe(sign*gap,sig),"aligned_body":safe(sign*body,sig),
        "close_location":sign*coord,"rejection_wick":rej,"range_ATR":safe(tr,tr.shift().rolling(14).mean()),
        "relative_volume":safe(vol,vol.shift().rolling(21).median()),
        "shock":safe(abs(r),sig),"prior_trend21":safe(net,sig*np.sqrt(21)),
    })
    a = pd.DataFrame(out,index=frame.index)
    a["x"] = x
    a["direction"] = sign
    a["gap_product"] = sign*gap
    a["body_product"] = sign*body
    a["breakout"] = ((c>prev.rolling(21).max())|(c<prev.rolling(21).min())).astype(float)
    return a.replace([np.inf,-np.inf],np.nan)


def regimes(a):
    pre = a.loc[(a.index>="2017-01-03") & (a.index<SPLIT)]
    levels = {}
    out = {}
    def quantiles(key, values=(1/3,2/3)):
        cuts = pre[key].dropna().quantile(list(values)).values
        levels[key] = cuts.tolist()
        x = a[key]
        return np.select([x.isna(),x<=cuts[0],x>=cuts[-1]],["missing","low","high"],default="mid")
    def group(key, labels):
        out[key] = pd.Series(labels,index=a.index)
    for field in ("vol21","du21","down21","up21","severity21","freq21","concentration21",
                  "vol5/21","vol21/63","vol63/252","up5/21","down5/21",
                  "up21/63","down21/63","up63/252","down63/252",
                  "imbalance_change5/21","imbalance_change21/63","imbalance_change63/252"):
        group(field,quantiles(field))
    for key in ("vol21","du21","concentration21"):
        assert len(levels[key])==2
    group("vol_and_asymmetry",out["vol21"]+"_"+out["du21"])
    group("down_and_concentration",out["down21"]+"_"+out["concentration21"])
    group("fast_and_slow",out["vol5/21"]+"_"+out["vol21/63"])
    group("up_and_down",out["up5/21"]+"_"+out["down5/21"])
    cutoff = float(pre.ER21.median())
    levels["ER21"]=[cutoff]
    group("trend",np.select([a.ER21<=cutoff,a.aligned_ER21>0],["choppy","with_trend"],default="against_trend"))
    group("candle",np.select([a.close_location>=.5,a.close_location<=-.5],
                             ["finish_strong","finish_rejected"],default="middle"))
    group("gap",np.select([a.gap_product<0,a.body_product<0,a.gap_product==0],
                          ["cross_prior","fade","no_gap"],default="extend"))
    group("channel",np.where(a.breakout==1,"new_extreme","inside"))
    return out,levels


def support(frame, groups, lag, horizon=5):
    records = []
    for key, labels in groups.items():
        for level in sorted(labels.unique()):
            if "missing" in level:
                continue
            active = (labels==level)&frame.x.ne(0)&frame.x.notna()&frame.vol252.notna()
            for part,lo,hi in [("train","2017-01-03",SPLIT),("review",SPLIT,"2026-12-31")]:
                mask = active & (frame.index>=lo)&(frame.index<hi)
                dates = frame.index.to_numpy()
                eligible = np.flatnonzero(mask)
                eligible = eligible[eligible+lag+horizon<len(frame)]
                eligible = eligible[dates[eligible+lag+horizon]<hi]
                take = []
                for i in eligible:
                    if not take or i>=take[-1]+horizon:
                        take.append(int(i))
                count = Counter(dates[i][:4] for i in take)
                records.append(dict(group=key,level=level,window=part,days=len(eligible),
                                    nonoverlap=len(take),years=dict(count)))
    return records


def inputs():
    frames = {}
    summary = {}
    for name in INSTRUMENTS:
        data, source = bars(name)
        assert data.index.is_monotonic_increasing and not data.index.has_duplicates
        a = features(data,name)
        groups,threshold = regimes(a)
        lag = 2 if name=="BTC" else 1
        frames[name] = (data,a,groups,lag)
        summary[name] = dict(source_sha256=source,start=data.index[0],end=data.index[-1],n=len(data),
                             missing_ohlc=int(data[["open","high","low","close"]].isna().any(axis=1).sum()),
                             thresholds=threshold,support=support(a,groups,lag))
    return frames, summary


def protocol(summary):
    return dict(
        strategy_id="FH-K-REGIMES",strategy_version="1.0.0",research_only=True,
        baseline="Zero extra adjustment at the native feedback coefficient",
        controls=["FH-K-UNIT-PLUS@1.0.0","FH-K-UNIT-MINUS@1.0.0"],
        capital="marginal exposure per close dollar, no pooled capital or new account",
        windows={"start":"2017-01-03","review":SPLIT,"last_etf":"2026-12-10","last_btc":"2026-10-20"},
        parameters=dict(
            indicators="All 67 prior volatility or shape indicators as defined by features(). Directional RSI is simple rolling 14. Three RMS horizons and 252, log returns through t-1. du=D/U, D²/(U²+D²), freq=sqrt(N-/N+), severity=negative/positive conditional RMS, concentration=max negative square / sum of negative squares. Short side measured in profit orientation.",
            bins="Thresholds from pre-split date only. Tabulate all groups including overlapping windows, daily averages per unit signal notional. Threshold cases descriptive. Denominator near zero is missing. Weak support <30 nonoverlap or <3 years flagged.",
            identification="Label for increasing K is -sign(x)*Y, Y marked open-to-open P&L per close dollar. Separate marginal gross reversal from the all-in round trip fee. +1 and -1 compare with native. SOXS price shock reversed and risk scaled by three. No reuse of future prices to form market states.",
            primary="Five-session historical review, equal-weight average of per-market residual Spearman across SPY,QQQ,SOXX,GLD,SLV. Asset-specific ranks. Partial out shock size, sign, year effects, sign x size. Also report residuals after direction-aligned prior trend and total volatility. SOXS and BTC are external descriptive comparisons.",
            family="All indicators incl 5/21,21/63,63/252 and disjoint analogues. Common-date circular moving blocks of 40 sessions, 3999 draws. Simultaneous 95% absolute max standardized influence threshold. Other horizons 1/20 and cells descriptive. No multiple use as independent evidence.",
            paths="Report gross and net side marks, number of non-overlapping intervals per series, sign stability across instruments and costs. Audit actual Z6.117 K and current local authority separately. No strategy or ranking search.",
            seed=SEED,bootstrap=DRAWS,
        ),
        data_visibility=dict(sources={name:summary[name]["source_sha256"] for name in summary},
                             code_sha256=prior.sha(Path(__file__)),grade="consumed development archive",
                             receipts="same-day adjusted OHLC ETF. BTC public archive, separate UTC lag. No fabricated arrival metadata."),
        execution="t close known, first ETF open t+1, BTC t+2 for ordinary UTC close after 15m; unwind at open t+lag+h. h=1/5/20. Marginal prices, not executed orders.",
        costs={"main":.001,"stress":.003,"SOXS_short_annual":[.03,.08],"basis":"round trip on entry and exit notionals"},
        scoring="Describe incremental K beyond the no-adjustment point. No economic validation without fresh data, full execution rules and funding.",
        stop="One preregistered indicator and market-state diagnostic. No optimization based on results. Keep all weak, negative and missing cells.",
    )


def outcomes(data,name,h,lag):
    cl = data.close
    opening = data.open
    entry = opening.shift(-lag)
    exit_price = opening.shift(-(lag+h))
    flip = -1 if name=="SOXS" else 1
    y = flip*(exit_price-entry)/cl
    turnover = (exit_price+entry)/cl
    borrow = pd.Series(0.,index=cl.index)
    if flip < 0:
        dates = pd.to_datetime(cl.index)
        gaps = pd.Series(dates.to_series().diff().dt.days.to_numpy(),index=cl.index).shift(-1)
        borrow = sum((cl*gaps).shift(-lag-i) for i in range(h))/cl/365
    return y, turnover, borrow


def matched_rank(a,b):
    mask = np.isfinite(a)&np.isfinite(b)
    if mask.sum()<10:
        return None
    ra = pd.Series(a[mask]).rank().values
    rb = pd.Series(b[mask]).rank().values
    if not ra.std() or not rb.std():
        return None
    return float(np.corrcoef(ra,rb)[0,1])


def correlations(name,data,a,lag,h):
    y,_,_ = outcomes(data,name,h,lag)
    r = -a.direction*y
    keep = (a.index>=SPLIT)&a.vol252.notna()&a.x.ne(0)&r.notna()&a.shock.notna()
    years = pd.to_datetime(a.index).year
    groups = pd.get_dummies(years,drop_first=True,dtype=float).to_numpy()
    frame = {}
    for col in a.columns[:-5]:
        idx = np.asarray(keep & a[col].notna())
        xx = a.loc[idx,col].rank().to_numpy()
        yy = r[idx].rank().to_numpy()
        sign = a.direction[idx].to_numpy()
        magnitude = a.shock[idx].rank(pct=True).to_numpy()
        controls = np.column_stack([np.ones(len(xx)),sign,magnitude,sign*magnitude,groups[idx]])
        extra = np.column_stack([controls,a.vol21[idx].rank(pct=True),a.aligned_ER21[idx].rank(pct=True)])
        def residuals(mat):
            u = np.column_stack([xx,yy])
            return u-mat@np.linalg.lstsq(mat,u,rcond=1e-10)[0]
        def product(mat):
            u,v = mat.T
            if min(u.std(),v.std())<1e-7:
                return None, None
            u,v = (u-u.mean())/u.std(),(v-v.mean())/v.std()
            rho = np.mean(u*v)
            return float(rho),u*v-rho*(u*u+v*v)/2
        if len(xx)<30:
            continue
        raw,_ = product(np.column_stack([xx,yy]))
        rho,psi = product(residuals(controls))
        more,_ = product(residuals(extra))
        if rho is None:
            continue
        influence = np.zeros(len(a))
        influence[idx] = psi/len(xx)
        frame[col] = (dict(asset=name,indicator=col,horizon=h,n=int(idx.sum()),rank_ic=raw,
                           partial_ic=rho,partial_with_vol_trend=more),influence)
    return frame


def simultaneous(frames, signals):
    cols = sorted(set.intersection(*(set(signals[n]) for n in PRIMARY)))
    reference = frames["SPY"][0].index
    assert all(frames[n][0].index.equals(reference) for n in PRIMARY)
    review = (reference>=SPLIT)&(np.arange(len(reference))+6<len(reference))
    scores = np.array([[signals[n][c][0]["partial_ic"] for c in cols] for n in PRIMARY])
    influence = np.mean([np.column_stack([signals[n][c][1][review] for c in cols]) for n in PRIMARY],axis=0)
    mean = scores.mean(axis=0)
    n = int(review.sum())
    rng = np.random.default_rng(SEED)
    length = 40
    # Prefix sums give the influence of each block, including blocks wrapping at the end.
    cum = np.vstack([np.zeros(len(cols)), np.cumsum(np.vstack([influence,influence]),axis=0)])
    sims = np.zeros((DRAWS,len(cols)))
    for t in range(0,n,length):
        ix = rng.integers(0,n,size=DRAWS)
        sims += cum[ix+min(length,n-t)]-cum[ix]
    se = sims.std(axis=0,ddof=1)
    assert min(se)>0
    max_t = np.max(abs(sims/se),axis=1)
    threshold = float(np.quantile(max_t,.95))
    output=[]
    for i,col in enumerate(cols):
        more = [signals[n][col][0]["partial_with_vol_trend"] for n in PRIMARY]
        output.append(dict(indicator=col,mean=float(mean[i]),low=float(mean[i]-threshold*se[i]),
                           high=float(mean[i]+threshold*se[i]),se=float(se[i]),critical=threshold,
                           adjusted_p=float((1+sum(max_t>=abs(mean[i])/se[i]))/(DRAWS+1)),
                           market_positive=int(sum(scores[:,i]>0)),
                           additional_controls=float(np.mean(more)) if all(x is not None for x in more) else None))
    return output


def actual_short(a):
    # The already selected controller can be correlated with an indicator by construction.
    rows = [r for r in prior.semi.read(prior.semi.root/"main_ledger.csv") if r["key"]==prior.semi.dynamic]
    k = np.array([float(r["K"]) for r in rows])
    active = np.array([r["reason"]=="k" for r in rows])
    x = a.loc[[r["signal"] for r in rows]]
    result = []
    for col in x.columns[:-5]:
        for side,idx in [("all",np.ones(len(x),bool)),("up",np.asarray(x.direction>0)),("down",np.asarray(x.direction<0))]:
            v = x[col].to_numpy()
            result.append(dict(indicator=col,side=side,valid=int(np.sum(idx&np.isfinite(v))),
                               controller_rho=matched_rank(v[idx],k[idx]),
                               active_flag_rho=matched_rank(v[idx],active[idx])))
    return result


def stats_by_state(name,data,a,groups,lag):
    output=[]
    for h in (1,5,20):
        y,turn,borrow = outcomes(data,name,h,lag)
        base = a.vol252.notna() & a.x.ne(0) & y.notna()
        exit_dates = pd.Series(data.index,index=data.index).shift(-lag-h)
        sign = a.direction.to_numpy()
        magnitude = np.abs(a.x.to_numpy())
        for period,mask in [
            ("pre",base & (a.index>="2017-01-03") & (exit_dates<SPLIT)),
            ("review",base & (a.index>=SPLIT)),
        ]:
            for key,states in groups.items():
                for level in sorted(states.unique()):
                    if "missing" in level:
                        continue
                    ii=np.flatnonzero(mask & (states==level))
                    for side,idx in [("both",ii),("up",ii[sign[ii]>0]),("down",ii[sign[ii]<0])]:
                        if not len(idx):
                            continue
                        nonoverlap=[]
                        for i in idx:
                            if not nonoverlap or i>=nonoverlap[-1]+h:
                                nonoverlap.append(i)
                        years=len(set(data.index[i][:4] for i in nonoverlap))
                        cash=y.to_numpy()[idx]
                        weight=magnitude[idx]
                        w=weight/weight.sum()
                        rev=-sign[idx]*cash
                        row=dict(asset=name,group=key,level=level,side=side,window=period,horizon=h,
                                 n=len(idx),nonoverlap=len(nonoverlap),years=years,
                                 enough=len(nonoverlap)>=30 and years>=3,
                                 reversal_bp=float(1e4*(w@rev)),flat_reversal_bp=float(1e4*rev.mean()),
                                 reversal_rate=float(np.mean(rev>0)),
                                 mean_shock=float(weight.mean()))
                        for cost,f in COSTS.items():
                            funding=borrow.to_numpy()[idx]*prior.COSTS[cost][1]
                            net=-sign[idx]*(cash-funding)
                            charge=f*turn.to_numpy()[idx]
                            row[cost+"_upK_bp"]=float(1e4*(w@(net-charge)))
                            row[cost+"_downK_bp"]=float(1e4*(w@(-net-charge)))
                        output.append(row)
    return output


def grouped(rows):
    data = pd.DataFrame([r for r in rows if r["asset"] in PRIMARY])
    out=[]
    for keys,part in data.groupby(["group","level","side","window","horizon"]):
        if len(part)!=5:
            continue
        summary=dict(zip(["group","level","side","window","horizon"],keys))
        summary.update(n=int(part.n.sum()),min_nonoverlap=int(part.nonoverlap.min()),
                       supported=int(part.enough.sum()),markets_positive=int(sum(part.reversal_bp>0)))
        for col in ["reversal_bp","flat_reversal_bp","reversal_rate","main_upK_bp","main_downK_bp","stress_upK_bp","stress_downK_bp"]:
            summary[col]=float(part[col].mean())
        out.append(summary)
    return out


def save(name,value):
    data=json.dumps(value,ensure_ascii=False,allow_nan=False,separators=(",",":"),
                    default=lambda x:x.item()).encode("utf8")+b"\n"
    dest=ROOT/name
    if dest.exists():
        assert dest.read_bytes()==data
    else:
        atomic_write(dest,data)


def run():
    ROOT.mkdir(exist_ok=True)
    with catalog.catalog_lock(ROOT):
        frames,measured=inputs()
        frozen=protocol(measured)
        write_frozen(ROOT/"protocol.json",frozen)
        if (ROOT/"results.json").exists():
            print("verified",prior.verify(ROOT))
            return
        save("support.json",measured)
        cells,correlation=[],[]
        primary={}
        for name,(d,a,groups,lag) in frames.items():
            for n in (len(d)//2,len(d)-70):
                pd.testing.assert_frame_equal(features(d.iloc[:n],name),a.iloc[:n],check_exact=False,rtol=1e-11,atol=1e-13)
            cells.extend(stats_by_state(name,d,a,groups,lag))
            for h in (1,5,20):
                records=correlations(name,d,a,lag,h)
                correlation.extend(row for row,_ in records.values())
                if h==5:
                    primary[name]=records
        joined=simultaneous(frames,primary)
        save("correlations.json",correlation)
        save("joint.json",joined)
        save("observed_k.json",actual_short(frames["SOXS"][1]))
        save("states.json",cells)
        save("pooled.json",grouped(cells))
        prior.semi.finish(ROOT,dict(tables=len(cells),correlations=len(correlation),
                                   family=len(joined),prefix_checks=2*len(frames),
                                   grade="exploratory"),code=prior.sha(Path(__file__)))
        print("verified",prior.verify(ROOT))


if __name__=="__main__":
    run()
