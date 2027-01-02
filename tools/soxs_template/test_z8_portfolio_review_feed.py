"""Synthetic market observations for the isolated SaaS integration tests."""
import json
import numpy as np
from . import z8_ms275e_handoff as h

def samples():
    days = list(h.clock.model.x.PH.F.schedule("2025-11-01", "2027-01-05"))
    marks = np.exp(np.random.default_rng(275).normal(0, .02, (len(days), 2)).cumsum(axis=0))
    for day in days[-3:]:
        i = days.index(day)
        pairs = marks[i - 252:i + 1]
        votes, energy = h.parent.signals(pairs)
        signal = dict(base=[0, .15, .09, .11], demand=[0, .14, .10, .10],
                      centre=1/3, vote=1/3, ok=[True]*3, prior_fast=[-1]*3, diag=[.001]*3,
                      panel=np.zeros((3, 14)).tolist(), eff=[[.1, .2, -.2]]*3,
                      direction=[["2026-11-26" if d == "2026-11-27" else d, 1/3, .35] for d in days[i-63:i+1]])
        row = dict(day=day, prior=days[i-1], semi_base=1., prior_base=1., semi_used=1., brake=0.,
                   selection=dict(day=day, lead=-1, valid=[False]*4, guard=[0]*4),
                   mark_days=days[i-252:i+1], sleeve_marks=pairs.tolist(), votes=votes[::2].tolist(),
                   energy=energy.tolist(), signal=signal, request=[0, .15*1.075, .09*1.075, .11*1.075, -.04, 0, 0],
                   upstream="synthetic-" + day)
        yield dict(Session=dict(Day=day, Previous=days[i-1], CloseMS=h.clock.times(day)[0]), Row=row)

if __name__ == "__main__":
    print(json.dumps(list(samples()), allow_nan=False))
