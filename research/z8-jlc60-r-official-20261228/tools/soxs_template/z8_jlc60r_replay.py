"""Recompute the frozen JLC60-R paths and extract only simulated baseline inputs."""
import argparse
import hashlib

import numpy as np

from . import z8_jla_panel as sim, z8_jlv_ledger as motor
from .z8_jyp06_replay import compare, require
from .backtest_catalog import read_json
from tools.market.jm8_v11 import write_frozen

KEY = 'JLC60-R'
ID = 'Z8.JLC60-R@0.1.0'
SPEC = ('same', 'cool', 'ends', 'face')
CASES = ('normal','single','stuck','half','half3','exOil','native')
REG = sim.R.parent / 'research_champions'
BUNDLE = REG / 'jlc60-r-v0.1.0'
THIRD = ['LLY','GLD','SLV','BNO']


def collect(cost):
    frames = []
    class Probe(motor.Gate):
        def start(self,i,total,snap,common):
            self.in_age=snap[3].copy()
            super().start(i,total,snap,common)

        def account(self, universe, q, wanted, cl, eq):
            super().account(universe,q,wanted,cl,eq)
            self.old3 = [q.get(s,0.)*cl[s]/eq for s in universe]
            self.new3 = [wanted[s]*cl[s]/eq for s in universe]
            require(not any(self.old3[4:]+self.new3[4:]), '非四标的历史持仓')

        def apply(self,i,raw,share,r,common,fv):
            require(self.on and self.spec['h']==12, 'JLC60-R 许可与压力参数变化')
            carry=self.carry5.copy()
            if i and not self.native:carry[4:]=self.net
            frame = dict(day=sim.d34[i], pre_age_core=raw.tolist(), prior_core=carry.tolist(),
                         held=self.pos.tolist()+self.old3[:4],pending=self.pending.tolist()+[0.]*4,
                         inventory_age=self.in_age.tolist(),third=self.new3[:4],
                         reserve=float(r['reserve']),third_limit=min(float(r['ceiling_trade']),float(r['reserve'])))
            frames.append(frame)
            return super().apply(i,raw,share,r,common,fv)

    require(list(sim.j.names[:4])==THIRD, '标的顺序不一致')
    x=sim.d.locally(motor.allocate,Gate=Probe)(cost,SPEC[:3])
    require(len(frames)==1300,'三仓交接帧不全')
    np.testing.assert_allclose([sum(r['third'])for r in frames],x['third'],atol=1e-10)
    np.testing.assert_allclose([sum(r['held'][7:])for r in frames],x['prior'],atol=1e-10)
    return x,frames


def replay(cost, capture=False):
    require(__debug__ and sim.family9[KEY]==SPEC and sim.whole8[KEY]==SPEC[:3] and sim.version(KEY)==ID,'JLC60-R 身份漂移')
    require((sim.d34[0],sim.d34[982],sim.d34[-1])==('2021-10-06','2025-09-05','2026-12-10'),'窗口变化')
    sim.boot()
    proof=[]
    for case in CASES:
        if case=='native':
            sim.nt.prepare_native()
        path=sim.follow/f'normal-{cost}-{KEY}.npz' if case=='normal' else sim.tcase(KEY)/f'{case}-{cost}-{KEY}.npz'
        if case=='normal':
            x,frames=collect(cost)
            compare(x,sim.view9(cost,KEY))
        else:
            x=motor.allocate(cost,SPEC[:3],case)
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
    parser=argparse.ArgumentParser(description='JLC60-R 只读历史对账')
    parser.add_argument('cost',choices=['main','stress'])
    parser.add_argument('--capture',action='store_true')
    args=parser.parse_args()
    if args.capture:BUNDLE.mkdir(exist_ok=True)
    replay(args.cost,args.capture)


