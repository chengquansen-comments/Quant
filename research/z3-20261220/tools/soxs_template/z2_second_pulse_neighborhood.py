"""Local parameter checks around the two-pulse version with 458 pressure closes."""

from itertools import product
from pathlib import Path
from types import FunctionType

from . import z2_drawdown_second_pulse as parent
from .backtest_catalog import read_json

ID,VERSION='z2-second-pulse-neighborhood','0.1.0'
SOURCE=parent.RUN
RUN=SOURCE.parent/f'{ID}_20261205'
REF='z2-second-pulse-01@0.1.0'
CASES={REF:parent.CASES[REF]}|{
    f'z2-pulse-near-{i:02d}@{VERSION}':dict(early=False,retrace=retrace,local_drop=drop,reserve=reserve)
    for i,(retrace,drop,reserve) in enumerate(product((.30,.35,.45),(.015,.018),(.14,.22,.26)),1)
}


def run():
    frozen=read_json(SOURCE/'results.json')
    hashes={SOURCE/'protocol.json':frozen['protocol_sha256'],SOURCE/'results.json':parent.Z1.digest(SOURCE/'results.json'),
            **{SOURCE/n:h for n,h in frozen['artifacts_sha256'].items()}}
    parent.Z1.verify_hashes(hashes)
    hashes[Path(parent.__file__)]=parent.Z1.digest(Path(parent.__file__))
    kwargs={**parent.run.__globals__,'ID':ID,'VERSION':VERSION,'RUN':RUN,'CASES':CASES,
            '__file__':str(Path(__file__))}

    class ClockInputs:
        def __getattr__(self,name):
            return getattr(parent.clock,name)

        def anchor_inputs(self):
            record,days,clocks,anchors,evidence=parent.clock.anchor_inputs()
            return record,days,clocks,anchors,{**evidence,**hashes}

    kwargs['clock']=ClockInputs()
    FunctionType(parent.run.__code__,kwargs)()
    check=read_json(RUN/'results.json')['metrics']
    for cost,variants in check.items():
        assert variants[REF]==frozen['metrics'][cost][REF]


if __name__=='__main__':
    run()
