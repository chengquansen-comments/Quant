"""Freeze bounded public Binance minute evidence for the v2 execution study."""
import concurrent.futures
import csv
import datetime as dt
import hashlib
import io
import json
from pathlib import Path
import urllib.error
import urllib.request
import zipfile

from tools.data_center.storage import UTC, atomic_write
from .candidate_perp_study import schedule
from .outer_research_study import save
from .weather_independent_v2_study import three

LISTED = {'SOXS': ('SOXSUSDT', 'futures/um', '2026-07-16'),
          'SOXL': ('SOXLBUSDT', 'spot', '2026-07-07'),
          'SPY': ('SPYBUSDT', 'spot', '2026-07-07'),
          'SMH': ('SMHBUSDT', 'spot', '2026-07-29')}
END = '2026-11-05'
ARCHIVE = 'https://data.binance.vision/data/'
PRIOR = three.ROOT / 'candidate_perp_inputs/20261104T224434_497285Z/klines'


def fetch(url):
    with urllib.request.urlopen(url, timeout=14) as response:
        data = response.read(12_000_001)
    if len(data) > 12_000_000:
        raise ValueError('ARCHIVE_SIZE')
    return data


def archive(job):
    folder, asset, symbol, market, period, slot = job
    name = f'{symbol}-1m-{slot}.zip'
    url = f'{ARCHIVE}{market}/{period}/klines/{symbol}/1m/{name}'
    local = PRIOR / name
    try:
        if asset == 'SOXS' and local.is_file():
            body, checksum = local.read_bytes(), local.with_suffix('.zip.CHECKSUM').read_bytes()
        else:
            checksum = fetch(url + '.CHECKSUM')
            body = fetch(url)
    except (urllib.error.URLError, TimeoutError) as error:
        return dict(asset=asset, slot=slot, url=url, error=str(error))
    digest = hashlib.sha256(body).hexdigest()
    parts = checksum.decode('ascii').split()
    if len(parts) != 2 or parts[0] != digest or parts[1].lstrip('*') != name:
        raise ValueError(f'ARCHIVE_CHECKSUM:{name}')
    with zipfile.ZipFile(io.BytesIO(body)) as z:
        member, = z.infolist()
        if member.filename != name[:-4] + '.csv' or member.file_size > 30_000_000:
            raise ValueError(f'ARCHIVE_MEMBER:{name}')
        rows = csv.reader(io.StringIO(z.read(member).decode('utf-8-sig')))
        wanted = {}
        sessions = schedule(LISTED[asset][2], END)
        for day, (opening, closing) in sessions.items():
            if day.startswith(slot):
                for stamp in (*range(opening, opening+300_000, 60_000),
                              *range(closing+60_000, closing+600_000, 60_000)):
                    wanted[stamp] = day
        points = {}
        for row in rows:
            if not row or row[0] == 'open_time':
                continue
            scale = 1000 if int(row[0]) > 10**14 else 1
            stamp = int(row[0]) // scale
            if stamp not in wanted:
                continue
            if (len(row) != 12 or stamp in points or int(row[6]) != int(row[0])+60_000*scale-1):
                raise ValueError(f'ARCHIVE_MINUTE:{name}:{stamp}')
            if float(row[5]) > 0 and int(row[8]) > 0:
                points[stamp] = [float(row[1]), float(row[7]), int(row[8])]
                if not points[stamp][0] > 0:
                    raise ValueError(f'ARCHIVE_PRICE:{name}:{stamp}')
    atomic_write(folder/'raw'/name, body)
    atomic_write(folder/'raw'/(name+'.CHECKSUM'), checksum)
    return dict(asset=asset, slot=slot, url=url, name=name, sha256=digest, points=points)


def collect():
    folder = three.ROOT/'research'/('weather_v2_execution_inputs_'+dt.datetime.now(UTC).strftime('%Y%m%dT%H%M%S_%fZ'))
    print(f'INPUT_FOLDER {folder}', flush=True)
    jobs = [(folder, asset, symbol, market, period, slot) for asset, (symbol, market, _) in LISTED.items()
            for period, slots in [('monthly', ('2026-07','2026-08','2026-09','2026-10')),
                                  ('daily', tuple(f'2026-11-{i:02d}' for i in range(2, 6)))] for slot in slots]
    points = {asset: {} for asset in LISTED}
    sources = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        for result in pool.map(archive, jobs):
            points[result['asset']].update(result.pop('points', {}))
            sources.append(result)
            print(result['asset'], result['slot'], result.get('error', 'PASS'), flush=True)
    save(folder, 'minutes.json', points)
    save(folder, 'manifest.json', dict(listed=LISTED, sources=sources, end=END,
                                     minutes_sha256=hashlib.sha256((folder/'minutes.json').read_bytes()).hexdigest()))
    print(f'INPUT_MANIFEST {folder}/manifest.json', flush=True)
    return folder


def load(folder):
    manifest = json.loads((folder/'manifest.json').read_bytes())
    body = (folder/'minutes.json').read_bytes()
    if hashlib.sha256(body).hexdigest() != manifest['minutes_sha256']:
        raise ValueError('EXECUTION_MINUTES_HASH')
    for row in manifest['sources']:
        if 'name' in row and hashlib.sha256((folder/'raw'/row['name']).read_bytes()).hexdigest() != row['sha256']:
            raise ValueError('EXECUTION_ARCHIVE_HASH')
    return {asset:{int(t):v for t,v in points.items()} for asset,points in json.loads(body).items()}, manifest


if __name__ == '__main__':
    collect()
