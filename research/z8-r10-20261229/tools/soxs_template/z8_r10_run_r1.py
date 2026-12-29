"""Frozen family of early R10 sleeves. No parameter selection."""
from .z8_r10_book_r1 import *
import sys,inspect,traceback
D=HOME/'z8-r10-delay_20261229'
from . import z8_r10_book_r1 as book,z8_r10_panel as panel
from .backtest_catalog import catalog_lock
PREV=HOME/'z8-r10-book_20261229'
RUN=HOME/'z8-r10-book-r1_20261229'
def freeze_run(run):
    run.mkdir(exist_ok=True);reg.identity();old.identity()
    assert verify(V)=='5f58d95fe328b4b36634c6137459afa548afbd0a724184fd974a5ee0f4192470'
    assert verify(OUT)=='1c6c03f1b924adbbbc6df8cb9e5a23ae219736f5ea7d9f2f445b6a48d58e1dfb'
    data={p.name:verify(p)for p in [OUT,V,D,F]}
    mods=[book,panel,credit,guard,z1,review,parent,jm,tech]
    scripts={p.name:digest(p)for p in [Path(__file__),*[Path(t.__file__)for t in mods]]}
    inputs=dict(registered={a.ID:digest(a.RECORD)for a in (reg,old)},parents=data,scripts=scripts,
             observation='日线 BTC、ETH UTC20 与当日纽约常规收盘完成后决策。周末只估值。无小时交易信号。仅在原始历史记录可得时使用原生数据。')
    p=dict(strategy_id='Z8.R10',strategy_version='0.1.1',variants={uid(k):v for k,v in variants.items()},
        baseline=reg.ID,controls=[old.ID,uid('B'),uid('Rcash'),uid('Rhold')],capital=SCALE,costs=FEE,
        execution='旧段 ETH 与恢复币篮子用次北京时间08现货开盘全额代理，第三仓次共同开盘，半导体沿用其日级原成交。手续费10/30基点。V7已内扣交易与借贷，另计外层调拨。加密现货不推算永续资金费。2021-10-06按账本初始名义差单边扣费，接冻结收盘收益序列。固定执行规模，指数逐期复利，禁止实单。',
        windows=dict(all=[DAY,'2026-12-10'],complete=['2017-01-03','2026-12-10'],solo=[DAY,'2020-12-31'],
          dual=['2020-12-31',END0],official=[END0,'2026-12-10'],hype='2025-09-05',rolling=[126,252],years='每年'),
        data_visibility=inputs,
        parameters=dict(primary=uid('R'),case='ETH 原腿独立，2021前禁用其他币仓位，BTC只作周期参照，现货代理。2021恢复原始参考目标及比例防守，2021-10-06交接。HYPE按原日。',
          warm='2016-12-09至2017-01-03半导体现金。完整252共同收益前双核心各半，不增配。之后按252期倒波动35%至65%，双月偏差25点，次期迁移。Rwait等完整预热。',
          risk='早段保留1.075倍、63/252投票、12期仓龄、净义务、80/95压力。第三仓195月选正分、以原实际空闲上限替代缺失的影子预留，2.5/5点，老仓占用。R只用获批本金，JLR96对照为三窗与强度。强度上限1.5倍。间隔老仓保留。加仓优先限新增。',
          checks='ETH原额度0.9/1.1，2倍集中、现金、一倍持有、延迟一共同期、半量减仓、旧仓阻塞、V7延迟、满预热。分年/两端滚动/均名义缩放诊断。固定自然年增量及撤最大、前三，八块组合交叉验证和DSR只作本族诊断。未涵盖原历史全部试验。'),
        scoring='原R十年延伸，双成本较低共同收盘Calmar优先。预先指定原腿R，无收益择优。以全段及ETH段分别对比。风险看日历最大回撤、20%独立事件与天数、恢复、尾损和压力缺口，未验收。')
    p['correction']=dict(prior=digest(PREV/'failed_run.json'),fix='对照B按原规则月初锁定分数强度，计名义允许1.5倍预留。换仓阻塞时旧仓按收盘本金与实际开盘双重约束新增。其余原编号逐值复算。')
    freeze(run,p)
def run():
    RUN.mkdir(exist_ok=True)
    with catalog_lock(RUN):
        freeze_run(RUN)
        errors={}
        for k in variants:
            for c in FEE:
                file=RUN/f'{k}-{c}.npz'
                if file.exists():continue
                try:
                    x=simulate(k,c)
                    if (PREV/file.name).exists():
                        with np.load(PREV/file.name)as prev:
                            for n in x:np.testing.assert_array_equal(x[n],prev[n])
                    store(file,**x);print(k,c,'verified',len(x['nav']),flush=True)
                except Exception as e:
                    errors[file.name]=traceback.format_exc()[-750:]
                    print(file.name,errors[file.name],flush=True)
                    if k=='R':break
            if k=='R' and errors:break
        if errors:
            write_frozen(RUN/'failed_run.json',dict(protocol_sha256=digest(RUN/'protocol.json'),errors=errors))
            raise ValueError('retained failed paths')
        finish(RUN,dict(history_only=True,official_changed=False,orders=False,paths=len(variants)*2))
        print(verify(RUN))
if __name__=='__main__':run()
