"""Binance Portfolio Margin USER_DATA reads. No trading endpoint is supported."""
import datetime as dt
import hashlib
import hmac
import json
import math
import os
from pathlib import Path
import time
import urllib.error
import urllib.parse
import urllib.request

import yaml

from tools.data_center.storage import UTC,canonical,atomic_write
from .monitor import ROOT

CONFIG=Path('H:/Quant/config.agent.binance.yaml')
TARGETS=('SOXSUSDT','SQQQUSDT')
PRIVATE=frozenset(('/papi/v1/account','/papi/v1/balance','/papi/v1/um/positionRisk',
    '/papi/v1/um/openOrders','/papi/v1/um/algo/openAlgoOrders'))


def number(value):
    x=float(value)
    if not math.isfinite(x):raise ValueError('NONFINITE_ACCOUNT_NUMBER')
    return x


class ReadOnlyPM:
    def __init__(self,config=CONFIG):
        obj=yaml.safe_load(os.path.expandvars(Path(config).read_text(encoding='utf-8'))) or {}
        exchange=obj.get('exchange',{})
        if str(exchange.get('name','')).lower()!='binance' or exchange.get('sandbox'):raise ValueError('BINANCE_PRODUCTION_CONFIG_REQUIRED')
        self.key=exchange.get('api_key');self.secret=exchange.get('secret_key')
        if not self.key or not self.secret:raise ValueError('BINANCE_READ_CREDENTIALS_MISSING')
        local=yaml.safe_load(Path('H:/Quant/config.agent.yaml').read_text(encoding='utf-8')) or {}
        proxy=local.get('data_center',{}).get('proxy')
        if proxy:os.environ['HTTP_PROXY']=os.environ['HTTPS_PROXY']=proxy
        self.offset=0;self.reads=[]

    def get(self,path,params=None):
        params=dict(params or {})
        if path in PRIVATE:
            if path.endswith(('openOrders','openAlgoOrders')) and params.get('symbol') not in TARGETS:raise ValueError('TARGET_SYMBOL_REQUIRED')
            params.update(timestamp=int(time.time()*1000)+self.offset,recvWindow=5000)
            query=urllib.parse.urlencode(params)
            signature=hmac.new(self.secret.encode(),query.encode(),hashlib.sha256).hexdigest()
            url='https://papi.binance.com'+path+'?'+query+'&signature='+signature
            headers={'X-MBX-APIKEY':self.key}
        elif path=='/api/v3/time':url='https://api.binance.com'+path;headers={}
        elif path=='/fapi/v1/exchangeInfo':url='https://fapi.binance.com'+path;headers={}
        else:raise ValueError('READ_ENDPOINT_NOT_ALLOWED')
        self.reads.append(path)
        try:
            with urllib.request.urlopen(urllib.request.Request(url,headers=headers,method='GET'),timeout=20) as response:
                result=json.load(response)
        except urllib.error.HTTPError as exc:
            try:code=json.loads(exc.read()).get('code')
            except Exception:code=None
            raise ValueError(f'BINANCE_READ_HTTP_{exc.code}_CODE_{code}') from None
        except (urllib.error.URLError,TimeoutError,OSError):raise ValueError('BINANCE_READ_NETWORK_FAILED') from None
        if isinstance(result,dict) and isinstance(result.get('code'),int) and result['code']<0:raise ValueError('BINANCE_READ_CODE_'+str(result['code']))
        return result


def normalize(account,rows,balances,metadata,orders,observed_at):
    equity=number(account['actualEquity']);haircut=number(account['accountEquity'])
    if equity<=0 or haircut<=0:raise ValueError('ACCOUNT_EQUITY_NONPOSITIVE')
    instruments={r['symbol']:r for r in metadata['symbols'] if r['symbol'] in TARGETS}
    if set(instruments)!=set(TARGETS):raise ValueError('TARGET_CONTRACT_METADATA_MISSING')
    positions=[];seen=set()
    for row in rows:
        if row.get('symbol') not in TARGETS:continue
        symbol=row['symbol'];identity=instruments[symbol];key=(symbol,row['positionSide'])
        if key in seen:raise ValueError('DUPLICATE_POSITION_SIDE')
        seen.add(key)
        if not (identity['pair']==symbol and identity['quoteAsset']=='USDT' and identity['contractType']=='TRADIFI_PERPETUAL'
                and identity['underlyingType']=='EQUITY' and identity['status']=='TRADING'):raise ValueError('TARGET_CONTRACT_IDENTITY_MISMATCH')
        qty=number(row['positionAmt']);side=row['positionSide']
        if side not in ('BOTH','LONG','SHORT'):raise ValueError('INVALID_POSITION_SIDE')
        if not (side=='SHORT' and qty!=0 or side=='BOTH' and qty<0):continue
        qty=abs(qty);mark=number(row['markPrice']);notional=abs(number(row['notional']))
        if mark<=0 or abs(qty*mark-notional)>max(.02,notional*1e-5):raise ValueError('CONTRACT_UNIT_NOTIONAL_MISMATCH')
        lot=next(f for f in identity['filters'] if f['filterType']=='LOT_SIZE')
        positions.append(dict(symbol=symbol,underlying=symbol.removesuffix('USDT'),market='PM_UM',side=side,
            short_quantity=qty,entry_price=number(row['entryPrice']),mark_price=mark,notional_usdt=notional,
            unrealized_pnl_usdt=number(row['unRealizedProfit']),liquidation_price=number(row['liquidationPrice']),
            leverage=number(row['leverage']),position_change_time=row['updateTime'],quantity_step=lot['stepSize'],
            min_quantity=lot['minQty'],max_quantity=lot['maxQty'],exposure_to_account_approx=notional/equity,
            open_orders=orders[symbol]))
    other_margin=[r['asset'] for r in balances if any(s in r['asset'] for s in ('SOXS','SQQQ')) and
        number(r.get('crossMarginAsset',0))-number(r.get('crossMarginBorrowed',0))-number(r.get('crossMarginInterest',0))<0]
    return dict(status='PASS_LIVE_READ',observed_at=observed_at,account_type='PORTFOLIO_MARGIN',
        actual_equity_usd=equity,collateral_equity_usd=haircut,available_balance=number(account['totalAvailableBalance']),
        initial_margin_usd=number(account['accountInitialMargin']),maintenance_margin_usd=number(account['accountMaintMargin']),
        uni_mmr=number(account['uniMMR']),account_status=account['accountStatus'],positions=positions,
        target_short_count=len(positions),other_um_position_count=sum(number(r['positionAmt'])!=0 and r['symbol'] not in TARGETS for r in rows),
        unverified_target_margin_assets=other_margin,
        units='Position quantities are Binance contract base units, not brokerage ETF shares; USDT/USD exposure comparison approximate',
        orders_enabled=False)


def collect(config=CONFIG):
    now=dt.datetime.now(UTC);report=dict(status='BLOCKED_LIVE_READ',observed_at=now.isoformat(),positions=None,orders_enabled=False)
    try:
        client=ReadOnlyPM(config);clock=number(client.get('/api/v3/time')['serverTime']);client.offset=int(clock)-int(time.time()*1000)
        if abs(client.offset)>120000:raise ValueError('BINANCE_CLOCK_DIVERGENCE')
        metadata=client.get('/fapi/v1/exchangeInfo');account=client.get('/papi/v1/account')
        balances=client.get('/papi/v1/balance');positions=client.get('/papi/v1/um/positionRisk');orders={}
        for symbol in TARGETS:
            rows=client.get('/papi/v1/um/openOrders',dict(symbol=symbol))
            algo=client.get('/papi/v1/um/algo/openAlgoOrders',dict(symbol=symbol))
            if isinstance(algo,dict):algo=algo.get('orders',algo.get('algoOrders'))
            if not isinstance(rows,list) or not isinstance(algo,list):raise ValueError('OPEN_ORDER_SCHEMA_UNVERIFIED')
            orders[symbol]=rows+algo
        end=dt.datetime.now(UTC)
        if (end-now).total_seconds()>45:raise ValueError('ACCOUNT_SNAPSHOT_FETCH_SPAN_EXCEEDED')
        report=normalize(account,positions,balances,metadata,orders,end.isoformat())
        report['endpoints_read']=client.reads;report['credential_source']=str(config)
        report['snapshot_span_seconds']=(end-now).total_seconds()
    except Exception as exc:
        report['reason']=str(exc) if isinstance(exc,ValueError) else type(exc).__name__
    data=canonical(report);sha=hashlib.sha256(data).hexdigest()
    atomic_write(ROOT/'binance_account'/'snapshots'/(sha+'.json'),data)
    atomic_write(ROOT/'binance_account'/'latest.json',canonical(dict(sha256=sha,status=report['status'])))
    report['snapshot_sha256']=sha
    return report
