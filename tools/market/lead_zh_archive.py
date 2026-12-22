from tools.market.lead_zh_fetch import *
from zipfile import ZipFile
import io,csv
def archive(job):
    s,m,start,n=job
    f=cache/f'{s}_{m}m_{start}_{n}.json'
    if f.exists():return
    cut=datetime.fromtimestamp(start/1000,timezone.utc)
    records=[]
    for day in (cut,cut+timedelta(days=1)):
        filename=f'{s}USDT-1m-{day.date()}.zip'
        local=cache/filename
        if not local.exists():
            url=f'https://data.binance.vision/data/futures/um/daily/klines/{s}USDT/1m/{filename}'
            res=requests.get(url,timeout=20)
            res.raise_for_status()
            assert res.content[:2]==b'PK',res.content[:80]
            local.write_bytes(res.content)
        with ZipFile(local) as z:
            for row in csv.reader(io.TextIOWrapper(z.open(z.namelist()[0]))):
                if not row[0].isdigit():continue
                for i in (0,6,8):row[i]=int(row[i])
                if start<=row[0]<start+n*60000:records.append(row)
    assert len(records)==n and all(v[0]==start+i*60000 for i,v in enumerate(records))
    f.write_text(json.dumps(records,separators=(',',':')),encoding='utf8')
    print('archive',f.name,flush=True)

if __name__=='__main__':
    for job in recent():
        archive(job)
