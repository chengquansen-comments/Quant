"""Export the calendar accounts, orders and fill reconciliation without price tapes."""
from pathlib import Path
from zipfile import ZipFile,ZIP_DEFLATED
from io import StringIO
from datetime import datetime,timezone,timedelta
import json,csv
from .z3_calendar_check import ROOT


def export(folder):
    data=json.loads((folder/'ledger.json').read_bytes())
    origin=data['origin']
    tz=timezone(timedelta(hours=8))
    def time(minute):return datetime.fromtimestamp((origin+minute*60000)/1000,tz).isoformat()
    names=data['symbols']
    def write(zipper,name,rows):
        stream=StringIO()
        csv.writer(stream).writerows(rows)
        zipper.writestr(name,stream.getvalue().encode('utf-8-sig'))
    with ZipFile(folder/'daily-orders.zip','w',compression=ZIP_DEFLATED,compresslevel=6) as out:
        for cost,t in data['paths'].items():
            for key,b in t.items():
                sub=cost+'/'+key+'/'
                accounts=[['信号日期','估值时点北京时间','期初权益','现金等价余额','期末权益','V7日账本入账','资金费有符号','交易费有符号','成交名义']+[s+kind for kind in ('数量','价格','价格损益') for s in names]]
                for day,at,start,cash,close,qty,prices,pnl,credit,funding,fee,turn in b['ledger']:
                    accounts.append([day,time(at),start,cash,close,credit,funding,fee,turn,*qty,*prices,*pnl])
                write(out,sub+'daily.csv',accounts)
                orders=[['模拟单号','信号日','时钟','合约','减仓','有符号数量','锚价','成交量','成交名义','未成交量','余量按末次限价估算','首挂北京时间','首挂限价','改单北京时间','改单限价','到期北京时间']]
                for oid,(day,kind,j,reducing,amount,anchor,filled,value,left,quotes) in enumerate(b['orders']):
                    orders.append([oid,day,kind,names[j],reducing,amount,anchor,filled,value,left,left*quotes[-1][2],time(quotes[0][0]),quotes[0][2],time(quotes[1][0]) if len(quotes)>1 else '',quotes[1][2] if len(quotes)>1 else '',time(quotes[-1][1])])
                write(out,sub+'orders.csv',orders)
                trades=[['模拟单号','合约','成交时点北京时间','限价','有符号数量','成交名义']]
                trades.extend([oid,names[j],time(stamp),px,qty,abs(px*qty)] for oid,j,stamp,px,qty in b['fills'])
                write(out,sub+'fills.csv',trades)
    with ZipFile(folder/'daily-orders.zip') as f:
        assert len(f.namelist())==78 and f.testzip() is None


if __name__=='__main__':export(ROOT/'z3-holiday-full_20261219')

