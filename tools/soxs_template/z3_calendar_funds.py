"""Extract only historical crypto funding entries from the inherited frozen panel."""
from .z3_calendar_inputs import ROOT
from tools.market import jm8_v11
from .z3_exit_quotes import s,read_json
if __name__=='__main__':
    ctx=s.src.targets_and_prices(read_json(s.src.RUN/'hype_extension.json'))[0]['main']
    f=[]
    for j,n in enumerate(s.CRYPTO):
        rows={r[0]:r for idx in (4,5) for r in ctx[idx].get(n,[])}
        f.extend((t,j,r[6],r[7]) for t,r in rows.items() if r[6] and 1633046400000<=t<1796936400000)
    jm8_v11.write_frozen(ROOT/'funds.json',sorted(f))
    print(len(f))
