"""Resume the frozen BZW40 design. Baseline candidate stress files live with the fifth round."""
from .z8_bzw39_40 import *
from . import z8_bzw39_40 as old40
def getpath(c,k,sc='normal'):
 if sc!='normal' and k in all36:return loadp(o40,c,stem(k,sc))
 return ref36(c,k,sc)
def build40():
 simplify()
 if not ok36(o40):
  if (o40/'protocol.json').exists():
   write_frozen(o40/'reader.json',dict(reason='A fourth-round anchor has normal ledger in its design directory but stress ledgers in 05-robust. Look up completed stress files there. No changes to the declared rules or objective.',patch=digest(Path(__file__))))
  with patch.object(old40,'ref36',getpath):design40()
 tasks40()
if __name__=='__main__':build40()

