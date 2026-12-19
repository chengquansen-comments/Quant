"""Read original evidence bytes from legacy JSON or compressed raw archives."""
import gzip
from pathlib import Path


def read_raw_bytes(root, reference):
    root = Path(root).resolve()
    ref = Path(reference)
    if ref.anchor or '..' in ref.parts or not ref.parts or ref.parts[0] != 'raw':
        raise ValueError('RAW_REFERENCE_OUTSIDE_ROOT')
    path = (root / ref).resolve(strict=True)
    if not path.is_relative_to(root / 'raw'):
        raise ValueError('RAW_REFERENCE_OUTSIDE_ROOT')
    if not (path.name.endswith('.json') or path.name.endswith('.json.gz')):
        raise ValueError('RAW_REFERENCE_UNSUPPORTED_FORMAT')
    if path.name.endswith('.json.gz'):
        with gzip.open(path, 'rb') as stream:
            return stream.read()
    return path.read_bytes()
