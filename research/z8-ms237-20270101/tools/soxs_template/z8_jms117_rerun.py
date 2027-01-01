"""Compatibility entry point. Preserve the frozen analysis path and its success digests."""
from .z8_jms117_reduce import search,family,patch,traceback
if __name__=='__main__':
    try:
        with patch.object(search,'family',family),patch.object(search,'traceback',traceback,create=True):
            search.run()
    except Exception:
        search.fail(search.P)
        raise
