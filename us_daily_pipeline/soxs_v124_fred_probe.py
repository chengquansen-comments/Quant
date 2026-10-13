"""SOXS v12.4: read-only FRED/ALFRED API connectivity check."""
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

SERIES = ('DGS2', 'DGS10', 'VIXCLS', 'BAMLH0A0HYM2')
OUT = Path('us_daily_pipeline/output/soxs/fred_vintage_gate.json')

def main():
    key = os.environ.get('FRED_API_KEY', '').strip()
    report = {'version': 'v12.4', 'run_utc': dt.datetime.now(dt.timezone.utc).isoformat(), 'series': {}, 'orders_enabled': False, 'pit_approved': False}
    if not key:
        report['status'] = 'BLOCKED_NO_FRED_API_KEY'
    else:
        for series in SERIES:
            args = {'series_id': series, 'api_key': key, 'file_type': 'json', 'observation_start': '2026-09-01', 'observation_end': '2026-09-30', 'realtime_start': '2026-10-01', 'realtime_end': '2026-10-01'}
            try:
                url = 'https://api.stlouisfed.org/fred/series/observations?' + urlencode(args)
                with urlopen(Request(url, headers={'User-Agent': 'SOXS-FRED-audit-v12.4'}), timeout=30) as response:
                    raw = response.read(2000001)
                if len(raw) > 2000000:
                    raise ValueError('RESPONSE_TOO_LARGE')
                body = json.loads(raw)
                if 'error_code' in body:
                    item = {'status': 'API_ERROR', 'error_code': body['error_code']}
                else:
                    obs = body.get('observations', [])
                    item = {'status': 'FETCH_OK', 'observation_count': len(obs), 'valid_count': sum(v.get('value') not in ('.', None) for v in obs), 'response_sha256': hashlib.sha256(raw).hexdigest()}
            except Exception as exc:
                item = {'status': 'FETCH_ERROR', 'error_type': type(exc).__name__}
            report['series'][series] = item
        report['status'] = 'FETCH_OK_PIT_NOT_CERTIFIED' if all(x['status'] == 'FETCH_OK' for x in report['series'].values()) else 'PARTIAL_OR_FAILED'
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'status': report['status'], 'series': report['series'], 'pit_approved': False}, ensure_ascii=False))
    if report['status'] != 'FETCH_OK_PIT_NOT_CERTIFIED':
        raise SystemExit(1)

if __name__ == '__main__':
    main()
