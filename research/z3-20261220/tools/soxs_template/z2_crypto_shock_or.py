"""Replay BTC-or-two-alt downside gates against registered Z2."""
from itertools import product

from . import z2_crypto_bottom_defense as core
from . import z2_crypto_shock_quorum as comparison
from .outer_research_study import save

ID='z2-crypto-shock-or'
VERSION='0.3.0'
RUN=core.ROOT/'research'/f'{ID}_20261205'
DEFAULT=f'z2-shock-or-b8-a10@{VERSION}'
VOTES={f'z2-shock-or-b{btc}-a{alt}@{VERSION}':(btc/100,alt/100,'btc_or_two')
       for btc,alt in product((6,8,10,12),(8,10,12,15))}
VOTES[comparison.MANDATORY]=comparison.VOTES[comparison.MANDATORY]


if __name__=='__main__':
    try:
        comparison.replay(run=RUN,variants=VOTES,default=DEFAULT,study_id=ID,version=VERSION)
    except Exception as error:
        save(RUN,'failed_run.json',dict(error=repr(error)))
        raise

