"""Z3 decision clock v1.0.0. Read-only, with an independent continuation journal."""
import argparse
import json
from datetime import timedelta
from pathlib import Path
from unittest.mock import patch

from . import z3_official as model, z3_shadow84 as shadow, z3_execution_v18 as v18
from .backtest_catalog import catalog_lock, read_json
import numpy as np

CLOCK = 'z3-after-crypto@1.0.0'
FIRST = '2026-12-24'
HOME = model.HOME / 'after-crypto-v1'
ACTIVE = model.REG / 'active_z3_clock.json'


def times(day):
    sessions = model.x.PH.F.schedule(day, day)
    if day not in sessions:
        raise ValueError('非纽约交易日')
    close = sessions[day][1]
    cut = model.x.r.closes(day)
    return close, cut, max(close, cut)


def latest(ms):
    day = model.quotes.datetime.fromtimestamp(ms / 1000, model.quotes.UTC).date()
    sessions = model.x.PH.F.schedule(str(day - timedelta(days=15)), str(day))
    return max(d for d, (_, close) in sessions.items() if max(close, model.x.r.closes(d)) <= ms)


def validate(frame, previous, ms):
    close, cut, decision = times(frame['day'])
    if (frame['close'], frame['crypto_cut'], frame['decision_ms']) != (close, cut, decision):
        raise ValueError('估值、加密信号或决策时点不符')
    if ms < decision:
        raise ValueError('两地收盘尚未全部完成')
    sessions = model.x.PH.F.schedule(previous, frame['day'])
    if sorted(sessions) != [previous, frame['day']] or frame['previous'] != previous:
        raise ValueError('共同交易日不连续')
    for key, shape in dict(share=(2,), position=(8,7), plan=(7,), protected=(4,),
                           part=(8,), ratio=(7,), sleeve_returns=(2,), crypto_return=(), base_growth=()).items():
        values = np.asarray(frame[key], dtype=float)
        if values.shape != shape or not np.isfinite(values).all():
            raise ValueError('输入缺失或无效 ' + key)
    if min(frame['ratio']) <= 0 or frame['base_growth'] <= 0:
        raise ValueError('价格或净值无效')


def review(packet=None):
    model.review()
    point = read_json(ACTIVE)
    if (point['clock'] != CLOCK or point['parent'] != model.f.FULL or point['orders_enabled']
            or point['code_sha256'] != model.digest(Path(__file__)) or point['first'] != FIRST):
        raise ValueError('决策时钟登记不一致')
    checkpoint = model.HOME / 'checkpoint.json'
    states = read_json(checkpoint)['states']
    table = model.g.tiers()
    parent = model.digest(checkpoint)
    prior = None
    outputs = None
    ms = shadow.now()
    with catalog_lock(HOME):
        files = sorted((model.HOME/'closes').glob('*.json'))
        files = [p for p in files if p.stem < FIRST] + sorted(HOME.glob('????-??-??.json'))
        if packet:
            files.append(Path(packet))
        for path in files:
            row = read_json(path)
            adding = packet is not None and path == Path(packet)
            if not adding and row['parent'] != parent:
                raise ValueError('账本摘要断链')
            if adding and (row['strategy'] != model.f.FULL or row['clock'] != CLOCK or row['day'] < FIRST):
                raise ValueError('追加包版本不符')
            inputs = row['inputs']
            if set(inputs) != set(states) or len({v['day'] for v in inputs.values()}) != 1:
                raise ValueError('双成本输入不一致')
            day = inputs['main']['day']
            prior, outputs = outputs, {}
            for cost, state in states.items():
                frame = inputs[cost]
                if day >= FIRST:
                    validate(frame, state['day'], ms)
                    # The frozen kernel checks availability against its close argument.
                    # Keep the actual valuation timestamp in the journal and all returns.
                    frame = dict(frame, close=frame['decision_ms'])
                else:
                    model.ready.check_packet(frame, state['day'])
                outputs[cost] = model.advance(state, frame, table, model.x.Z1.FEES[cost])
            if adding:
                if day != row['day'] or inputs['main']['previous'] != row['previous']:
                    raise ValueError('输入包日期不一致')
                path = HOME / (day+'.json')
                model.ready.put_new(path, dict(parent=parent, inputs=inputs, outputs=outputs, clock=CLOCK))
            elif outputs != row['outputs'] or path.stem != day:
                raise ValueError('账本未复现')
            parent = model.digest(path)
    if day < FIRST or day != latest(ms):
        raise ValueError('缺少最新已完成决策日输入')
    return dict(strategy=model.f.FULL, clock=CLOCK, orders_enabled=False, outputs=outputs,
                previous=prior['main'], decision_ms=times(day)[2])


def targets(day=None):
    shadow.verify()
    result = review()
    current, prior = result['outputs']['main'], result['previous']
    if day and current['day'] != day:
        raise ValueError('目标日不一致')
    return dict(day=current['day'], previous=prior['day'], weights=current['target'], prior=prior['target'])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=['review','append','plan','verify'], default='review', nargs='?')
    parser.add_argument('path', type=Path, nargs='?')
    args = parser.parse_args()
    if args.action in ('append','plan') and not args.path:
        parser.error('需要输入文件')
    if args.action == 'plan':
        v18.verify()
        with patch.object(shadow, 'targets', targets), patch.object(shadow, 'latest_completed', latest):
            result = v18.plan(read_json(args.path))
    elif args.action == 'verify':
        v18.verify()
        result = targets()
    else:
        result = review(args.path if args.action == 'append' else None)
    print(json.dumps(result, ensure_ascii=False))


if __name__ == '__main__':
    main()
