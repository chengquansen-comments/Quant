"""Recompute the frozen JLR96 paths and extract only simulated baseline inputs."""
import argparse
import hashlib
import inspect
import json
from pathlib import Path
from unittest.mock import patch

import numpy as np

from . import z8_jlr_audit as sim
from .z8_jyp06_replay import compare, require
from .backtest_catalog import read_json
from tools.market.jm8_v11 import write_frozen

KEY = 'JLR96'
ID = 'Z8.JLR96@0.1.0'
SPEC = ('two', 'guarded', 'boost', True, False, 12, .95, 'admit', True)
CASES = ('normal','single','stuck','half','half3','exOil','native')
REG = sim.R.parent / 'research_champions'
BUNDLE = REG / 'jlr96-v0.1.0'
THIRD = ['LLY','GLD','SLV','BNO']


def collect(cost):
    frames = []
    original = inspect.getsource

    def instrument(fn):
        text = original(fn)
        if fn is sim.ages:
            text = sim.only(text, '        shadow=carry.copy()',
                            '        gate.in_age=inv.data[i][3].copy()\n        shadow=carry.copy()')
        return text

    class Probe(sim.emergency()):
        def account(self, universe, q, wanted, cl, eq):
            super().account(universe,q,wanted,cl,eq)
            self.old3 = [q.get(s,0.)*cl[s]/eq for s in universe]
            self.new3 = [wanted[s]*cl[s]/eq for s in universe]
            require(not any(self.old3[4:]+self.new3[4:]), '非四标的历史持仓')

        def apply(self,i,raw,share,r,common,fv):
            require(not self.on and self.spec['line']==.95, 'JLR96 许可与压力参数变化')
            frame = dict(day=sim.d34[i], pre_age_core=raw.tolist(), prior_core=self.carry5.tolist(),
                         held=self.pos.tolist()+self.old3[:4],pending=self.pending.tolist()+[0.]*4,
                         inventory_age=self.in_age.tolist(),third=self.new3[:4],
                         reserve=float(r['reserve']),third_limit=float(r['ceiling_trade']))
            frames.append(frame)
            return super().apply(i,raw,share,r,common,fv)

    require(list(sim.j.names[:4])==THIRD, '标的顺序不一致')
    with patch.object(inspect,'getsource',instrument):
        x=sim.d.locally(sim.settled,emergency=lambda:Probe)(cost,SPEC)
    require(len(frames)==1300,'三仓交接帧不全')
    np.testing.assert_allclose([sum(r['third'])for r in frames],x['third'],atol=1e-10)
    np.testing.assert_allclose([sum(r['held'][7:])for r in frames],x['prior'],atol=1e-10)
    return x,frames


def replay(cost, capture=False):
    require(__debug__ and sim.netset[KEY]==SPEC and sim.version(KEY)==ID,'JLR96 身份漂移')
    require((sim.d34[0],sim.d34[982],sim.d34[-1])==('2021-10-06','2025-09-05','2026-12-10'),'窗口变化')
    sim.boot()
    proof=[]
    for case in CASES:
        if case=='native':
            sim.nt.prepare_native()
        path=sim.D5/f'{cost}-{KEY}.npz' if case=='normal' else sim.checkdir(KEY)/f'{case}-{cost}.npz'
        if case=='normal':
            x,frames=collect(cost)
        else:
            x=sim.settled(cost,SPEC,case)
        with np.load(path)as frozen:
            compare(x,frozen)
        n=94 if case=='native'else 1300
        require(len(x['nav'])==n+1 and len(x['decision'])==n and len(x['limits'])==n,'决策长度不符')
        pl=sim.money(x) if case!='native'else x['raw']
        np.testing.assert_allclose(np.diff(x['nav'])/x['nav'][:-1],pl.sum(1)/75000,atol=1e-9)
        proof.append(dict(cost=cost,case=case,n=n,fields=sorted(x),archive=path.relative_to(sim.R).as_posix(),
                          sha256=hashlib.sha256(path.read_bytes()).hexdigest()))
        if case=='normal':
            frame_path=BUNDLE/f'{cost}-inputs.json'
            packet=dict(strategy=ID,cost=cost,simulation_only=True,source=proof[-1]['sha256'],frames=frames)
            if capture:write_frozen(frame_path,packet)
            require(read_json(frame_path)==packet,'历史交接帧漂移')
        print(case,cost,n,flush=True)
    path=BUNDLE/f'{cost}-proof.json'
    data=dict(strategy=ID,spec=list(SPEC),history_only=True,orders_enabled=False,paths=proof)
    if capture:write_frozen(path,data)
    require(read_json(path)==data,'历史复核证据不一致')
    return proof


if __name__=='__main__':
    parser=argparse.ArgumentParser(description='JLR96 只读历史对账')
    parser.add_argument('cost',choices=['main','stress'])
    parser.add_argument('--capture',action='store_true')
    args=parser.parse_args()
    if args.capture:BUNDLE.mkdir(exist_ok=True)
    replay(args.cost,args.capture)

