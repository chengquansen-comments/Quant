from pathlib import Path
import sys,hashlib,json,os
import numpy as np
from tools.quant_research_slots import reserve
from tools.soxs_template import z8_ms275e_native_book as nb,z8_ms275e_pipe as pipe
from tools.soxs_template.z8_muq_base import *
from tools.soxs_template.z8_jms108_design import save,csvout
from tools.soxs_template.z8_ms275e_proof import evidence
H=R/'z8-ms275e-native_20270102'
CAT=R.parent/'backtest_catalog'/H.name
def files():
    root=Path('tools/soxs_template')
    return sorted([*Path('internal/strategies/ms275e').glob('*.go'),*Path('internal/saas/ms275ereview').glob('*.go'),*Path('cmd/saas-ms275e').glob('*.go'),Path('internal/adapters/backtest/ms275e.go'),Path('internal/saas/strategyregistry/registry.go'),Path('internal/saas/strategyregistry/ms275e.go'),*root.glob('z8_ms275e_native*.py'),root/'z8_ms275e_pipe.py'])
def freeze0(p):
    p.mkdir(exist_ok=True,parents=True)
    assert not(p/'protocol.json').exists()
    seals=evidence()
    assert read(Path('runbooks/official-portfolio-review.json'))['strategy']=='Z8.MS275E@0.1.0'
    z.freeze(p,dict(strategy_id='Z8.MS275E',strategy_version='0.1.0',variants={'native':'ms275e-native@1.0.0'},baseline='Z8.MS275E@0.1.0',
        capital=75000,costs=dict(main=.001,stress=.003),windows={k:[dates[i],dates[h],h-i]for k,(i,h)in phases.items()},
        parameters={'scale':1.075,'version':'z8-window@1.0.0','trial':p.name},
        data_visibility=dict(code={s.as_posix():digest(s)for s in files()},exe=digest(pipe.EXE),seals=seals),
        execution='原冻结日线时钟、三仓共用上游与交易适配。SaaS Step 驱动申请和许可，分钟只用于后续模拟成交与计价。前109期原代理衔接，实际1300期按同资金成本，净值复合。无账户输入、无交易。',
        scoring='同版实现对账，不调参。仓位及成交数量绝对误差1e-9，成交及损益金额1e-5 U，收益和回撤1e-10，净值相对1e-9。逐日对照，未覆盖单列。'))
def failed(p):
    import traceback
    if not (p/'failed_run.json').exists():z.write_frozen(p/'failed_run.json',dict(error=traceback.format_exc()[-3600:],protocol=digest(p/'protocol.json')))

def smoke():
    p=H/'00-integration'
    with reserve(maximum=1,startup_mib=1100,per_process_mib=1250):
        freeze0(p)
        try:
            with pipe.Session('backtest',dict(Cost='main'))as port:
                x,mm,ctx=nb.run('main',port)
                print('success',port.count,port.matches,len(ctx.ledger),len(ctx.orders),len(ctx.observed['fills']),flush=True)
                z.finish(p,dict(events=port.count,matches=port.matches,orders_enabled=False))
        except Exception:failed(p);raise
if __name__=='__main__':smoke()
