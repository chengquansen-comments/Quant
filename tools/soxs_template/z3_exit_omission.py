"""Post-hoc attribution of the two adjacent top contribution blocks."""
from . import z3_exit_quotes as q
from .z3_exit_quotes import Path,x,read_json,inp,prev,SEED,TABLE,s,c,g,p,catalog_lock,atomic_write

RUN=q.RUN.with_name('z3-exit-omission_20261219')


def run():
    hashes=q.z.pool.shared.old.verified(q.RUN)
    family=[k for k in q.CASES if 'r50@' in k or 'r25@' in k]
    parent=read_json(q.RUN/'protocol.json')
    protocol=dict(parent,strategy_id='z3-exit-omission',variants={k:q.CASES[k] for k in family},
                  scoring='事后反证，取消11月27日起至尾日的报价调整，另取消其前五个共同信号作为洗出检查。收益和覆盖率相对原Z3.20，无重新选参。',
                  data_visibility=dict(parent=hashes,script=x.Z1.digest(Path(__file__))))
    RUN.mkdir(exist_ok=True)
    with catalog_lock(RUN):
        p.jm8_v11.write_frozen(RUN/'protocol.json',protocol)
        panel=read_json(inp.PANEL)
        dates=panel['dates']
        clocks=x.PH.F.schedule(dates[0],dates[-1])
        tail=[q.long.j.v7.weather.REPORTS/('v7_'+v.replace('-','')+'_close_inputs')/'binance_completed_session.json' for v in dates if v>'2026-11-25']
        mins=prev.native_inputs(panel,read_json(prev.MAN),clocks,tail)
        dates=dates[-95:]
        old=read_json(s.OLD);ext=read_json(s.TAIL)['scenario']
        base=read_json(q.RUN/'results.json')['results']
        out={}
        lines=['# Z3.26 至 Z3.29 尾段撤销检查 v0.1.0','','|策略|成本|恢复原报价起日|收益|相对原版终值|减仓覆盖|','|---|---|---|---:|---:|---:|']
        for cost,b in read_json(s.RUN/'ledger.json').items():
            ctx=g.reconstruct(b,cost,old[cost],ext[cost],1)
            w=p.replay(b,ctx,TABLE,SEED,c.STD)[1][-95:]
            out[cost]={}
            for k in family:
                out[cost][k]={}
                for delta in (0,5):
                    i=dates.index('2026-11-27')-delta
                    a,book=q.native(mins,w,k,cost,'normal',skip=(i,95))
                    d=(1+a['total'])/(1+base[cost][q.OLD]['normal']['total'])-1
                    out[cost][k][dates[i]]=dict(result=a,nav=book['nav'],relative=d)
                    lines.append(f"|{k}|{cost}|{dates[i]}|{a['total']:.3%}|{d:+.3%}|{a['exit']['coverage']:.2%}|")
        atomic_write(RUN/'report.md',('\n'.join(lines)+'\n').encode())
        p.jm8_v11.write_frozen(RUN/'results.json',dict(strategy_id=protocol['strategy_id'],strategy_version='0.1.0',protocol_sha256=x.Z1.digest(RUN/'protocol.json'),artifacts_sha256={'report.md':x.Z1.digest(RUN/'report.md')},results=out))


if __name__=='__main__':
    run()

