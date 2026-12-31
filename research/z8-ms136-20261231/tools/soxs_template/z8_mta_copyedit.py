"""Typographic correction. Check the signed source and keep its original binding."""
from pathlib import Path
import json,hashlib
from .z8_mta_report import write,writer
def main():
    root=Path('data/local/soxs_template')
    h=root/'research/z8-ms103-114_20261230'
    cat=root/'backtest_catalog'/h.name
    source=cat/'MTA.binding.json'
    sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
    record=json.loads(source.read_bytes())
    for tag,inp,out in [('html',cat/'MTA.html',cat/'MTA.review.html'),('report',h/'report.md',h/'review.md')]:
        assert sha(inp)==record[tag]
        v=inp.read_bytes().decode()
        assert v.count('较较低索提诺')==3
        v=v.replace('较较低索提诺','较低索提诺').replace('按两档中较低索提诺最高','按两档索提诺的较低值最高').replace('MS114 全窗年化最高','MS114 在十二项主试验中全窗年化最高')
        write(out,v)
        record[tag]=sha(out)
    record.update(source=sha(source),editor=sha(Path(__file__)))
    writer.write_frozen(cat/'MTA.review.binding.json',record)
if __name__=='__main__':main()
