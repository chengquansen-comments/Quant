"""Final offline layout. Preserve the original renderer and the sealed research hashes."""
from pathlib import Path
import tempfile, view
def build(folder,dest):
    with tempfile.TemporaryDirectory() as tmp:
        page=Path(tmp)/'sw04.html'
        view.build(folder,page)
        src=page.read_bytes().decode('utf-8')
    tag='<div id="cards" class="stats" aria-live="polite"></div>'
    assert src.count(tag)==1
    src=src.replace(tag,'<div id="cards" aria-live="polite"></div>')
    src=src.replace('</style>','.stats b{white-space:nowrap}@media(max-width:360px){.stats b{font-size:18px}}@media(max-width:320px){.stats{grid-template-columns:1fr}}</style>')
    dest=Path(dest)
    dest.parent.mkdir(parents=True,exist_ok=True)
    dest.write_bytes(src.encode('utf-8'))
if __name__=='__main__':
    local=Path(__file__).resolve().parent
    if (local/'run').is_dir():build(local/'run',local/'catalog/SW04.html')
    else:
        root=local.parents[1]/'data/local/soxs_template'
        build(root/'research/z8-sw04_20261227',root/'backtest_catalog/z8-sw04_20261227/SW04.html')

