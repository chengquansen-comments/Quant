"""Broader immutable macro evidence catalogue; no strategy signals or account actions."""
import argparse
import datetime as dt
import hashlib
import json
from pathlib import Path
import urllib.error
import urllib.parse
import urllib.request

from tools.data_center.sources import credentials
from tools.data_center.storage import UTC, Store, atomic_write, canonical, day_ms
from .decade_inputs import macro_rows, MACRO_START, END
from .decade_credit_inputs import load_credit

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT/'data/local/data_center'
OUT = ROOT/'data/local/soxs_template/macro_breadth'
DECADE = ROOT/'data/local/soxs_template/decade_inputs/20261029T022049_846745Z/manifest.json'
ARCHIVES = ROOT/'data/local/soxs_template/macro_credit_probe/public_archive_20261029'
TREASURY = OUT/'treasury_audit_20261029/availability_audit.json'
GROUPS = {
    '美债利率与期限结构': ('DGS3MO','DGS2','DGS5','DGS10','DGS30','T10Y2Y','T10Y3M'),
    '实际利率与通胀预期': ('DFII5','DFII10','T5YIE','T10YIE','T5YIFR'),
    '货币市场': ('EFFR','SOFR'),
    '信用': ('BAMLH0A0HYM2','BAA10Y','AAA10Y'),
    '美元与流动性': ('DTWEXBGS','WALCL','WTREGEN','RRPONTSYD','WRESBAL'),
    '金融压力': ('NFCI','NFCICREDIT','STLFSI4','VIXCLS'),
    '经济与通胀': ('ICSA','UNRATE','INDPRO','CPIAUCSL','PCEPI','PERMIT','HOUST','TCU'),
    '能源': ('DCOILWTICO','DCOILBRENTEU')}
CATALOG = {s:group for group,series in GROUPS.items() for s in series}
MODE = 'BROAD_MACRO_CURRENT_AND_ARCHIVED_VINTAGE_NOT_PIT'


def sha(body):
    return hashlib.sha256(body).hexdigest()


def checked_index(path):
    result=json.loads(Path(path).read_bytes())
    if sha(canonical({k:v for k,v in result.items() if k!='content_sha256'}))!=result.get('content_sha256'):
        raise ValueError('BREADTH_SOURCE_INDEX_HASH_MISMATCH')
    return result


def request_identity(url,name,endpoint):
    parsed=urllib.parse.urlsplit(url);query=urllib.parse.parse_qs(parsed.query)
    expected='/fred/series'+('/observations' if endpoint=='observations' else '')
    if (parsed.scheme!='https' or parsed.netloc!='api.stlouisfed.org' or parsed.path!=expected
            or query.get('series_id')!=[name] or 'api_key' in query):
        raise ValueError('BREADTH_REQUEST_SERIES_IDENTITY')
    if endpoint=='observations' and (query.get('observation_start')!=[MACRO_START] or query.get('observation_end')!=[END]):
        raise ValueError('BREADTH_REQUEST_DATE_IDENTITY')


def metadata(payload, name):
    values = payload.get('seriess')
    if not isinstance(values,list) or len(values)!=1 or values[0].get('id')!=name:
        raise ValueError('FRED_METADATA_IDENTITY')
    row = values[0]
    return {k:row.get(k) for k in ('id','title','frequency','frequency_short','units',
        'units_short','seasonal_adjustment','observation_start','observation_end','last_updated','notes')}


def eligibility(name, item, meta):
    frequency = meta.get('frequency_short')
    # Monthly observation labels precede publication; PCE can normally be two labels behind.
    maximum_age = {'D':7,'W':14,'M':100}.get(frequency)
    first,last = item.get('first'),item.get('last')
    span = bool(first and last and maximum_age is not None and first<='2016-10-14'
        and (dt.date.fromisoformat(END)-dt.date.fromisoformat(last)).days<=maximum_age)
    reasons=[]
    if not span:reasons.append('缺少完整十年观测跨度；不拼接其他序列')
    if frequency=='M':reasons.append('月度发布日期与历史修订须补齐；本轮仅作背景')
    if name=='STLFSI4':reasons.append('第4版方法在2022年推出，早期回算不能冒充当时存在的信号')
    if name in ('NFCI','NFCICREDIT'):reasons.append('历史版本会修订，当前回算不代表当年可见')
    if name in ('WALCL','WTREGEN','WRESBAL'):reasons.append('H.4.1观测日不等于发布日；各表存量和平均值口径须区分')
    if name in ('RRPONTSYD','WALCL','WTREGEN','WRESBAL'):reasons.append('流动性表单位和采样时点不同，不直接相减或重复投票')
    if name in ('EFFR','SOFR'):reasons.append('纽约联储次营业日发布且可能当日下午修订，初值与终值分开')
    if name in ('T10Y2Y','T10Y3M','T5YIE','T10YIE','T5YIFR'):
        reasons.append('市场收盘后更新；衍生序列来源和历史计算方法须保留')
    if name=='BAMLH0A0HYM2':reasons.append('早期为交叉验证的原FRED公开归档，后段官方优先，非严格历史PIT')
    return dict(ten_year_observation_span=span,strict_pit=False,ready_for_production=False,
        role='背景及待补发布时间/版本' if frequency=='M' or name=='STLFSI4' else '可开展明确滞后代理的独立研究',
        limitations=reasons or ['尚缺逐次历史发布时间及版本验证'])


def local_inventory():
    store=Store(DATA,read_only=True)
    try:
        slots=','.join('?' for _ in CATALOG)
        rows=store.rows('observations',f"source='fred' AND series IN ({slots}) AND observation_time>=? AND observation_time<=?",
            (*CATALOG,day_ms(MACRO_START),day_ms(END)),
            columns=('series','observation_time','quality','value','published_at'))
    finally:store.close()
    result={}
    for name in CATALOG:
        selected=[r for r in rows if r['series']==name]
        dates=sorted({dt.datetime.fromtimestamp(r['observation_time']/1000,UTC).date().isoformat() for r in selected})
        result[name]=dict(rows=len(selected),observation_dates=len(dates),first=dates[0] if dates else None,
            last=dates[-1] if dates else None,published_at_unknown=sum(r['published_at'] is None for r in selected))
    return result


def report(result):
    lines=['# SOXS宏观指标广度与来源审计','',
        '固定历史截止2026-10-14，2015年起预热；仅扩展研究输入，不修改或运行策略，不称当前行情。',
        f'共{len(CATALOG)}项原始序列、{len(GROUPS)}组。十年观测跨度不等于历史PIT、即时可交易信号或已验证alpha。','',
        '|分组|指标|频率／单位|有效值|实际覆盖|十年观测跨度|研究角色|',
        '|---|---|---|---:|---|---|---|']
    for name,group in CATALOG.items():
        x=result['series'][name];item=x.get('data',{});meta=x.get('metadata',{});rule=x.get('eligibility',{})
        lines.append('|'+ '|'.join([group,name,str(meta.get('frequency'))+'／'+str(meta.get('units')),
            str(item.get('count',0)),str(item.get('first'))+'—'+str(item.get('last')),
            '是' if rule.get('ten_year_observation_span') else '否',rule.get('role',x['status'])])+'|')
    lines+=['','## 口径与研究边界','',
        'SOFR不足十年，不用EFFR回填其旧史；EFFR作为独立指标。STLFSI4在2022年推出，历史回算只能作带方法前视风险的诊断。',
        '月度经济指标的观测月、实际发布日、修订版本分开；现有快照未提供严格PIT，本轮不据此生成减仓或恢复意图。',
        '美债收益率、可交易债券价格和信用利差是不同量，不能把收益率变化当债券投资回报。利率使用基点变化，收益率曲线使用期限差及其变化，不计算可能过零利率或利差的百分比。',
        'WALCL、TGA、逆回购和准备金的单位、周时点/平均值及发布时间须对齐后才允许构造流动性代理。',
        '同一经济来源只算一组证据；多个期限、多个利差或含股票价格的压力指数不能当独立多数投票。',
        '逐项元数据、显式缺失、来源URL、原始SHA及本地原有覆盖见manifest.json。',
        '下一轮先分别检验利率冲击、曲线变化、信用恶化、美元/流动性收缩；减仓和恢复条件分开比较，不按全史事后调阈值。',
        '本轮未运行新增策略回测，不把指标面更宽称为策略已改进；原策略、账户、日报及checkpoint保持不变。']
    return '\n'.join(lines)+'\n'


def collect():
    folder=OUT/'inputs'/dt.datetime.now(UTC).strftime('%Y%m%dT%H%M%S_%fZ')
    keys=credentials(ROOT/'config.agent.yaml');key=str(keys.get('FRED_API_KEY') or '')
    if not key:raise ValueError('FRED_CREDENTIAL_MISSING')
    proxy=keys.get('proxy');opener=urllib.request.build_opener(urllib.request.ProxyHandler(
        {'http':proxy,'https':proxy} if proxy else {}))
    requests=[];cache={}
    treasury=checked_index(TREASURY)
    for x in treasury['series']:
        cache[(x['series'],'observations')]=x['observation_request']
        cache[(x['series'],'series')]=x['metadata_request']
    decade=checked_index(DECADE)
    for r in decade['requests']:
        if r['kind'].startswith('macro_'):
            cache[(r['kind'][6:],'observations')]=dict(raw_path=str(DECADE.parent/r['path']),raw_sha256=r['sha256'],url=r['url'])

    def fetch(name,endpoint):
        if (name,endpoint) in cache:
            old=cache[(name,endpoint)];body=Path(old['raw_path']).read_bytes()
            if sha(body)!=old['raw_sha256']:raise ValueError('REUSED_MACRO_RAW_HASH_MISMATCH')
            public_url=old.get('url') or old.get('source_url') or old.get('public_url')
            if not public_url:raise ValueError('REUSED_MACRO_REQUEST_IDENTITY_MISSING')
            request_identity(public_url,name,endpoint)
            record=dict(series=name,endpoint=endpoint,status=200,source_url=public_url,reused_from=old['raw_path'])
        else:
            params=dict(series_id=name,file_type='json')
            if endpoint=='observations':params.update(observation_start=MACRO_START,observation_end=END,sort_order='asc',limit=100000,offset=0)
            public_url='https://api.stlouisfed.org/fred/series'+('/observations' if endpoint=='observations' else '')+'?'+urllib.parse.urlencode(params)
            request=urllib.request.Request(public_url+'&api_key='+urllib.parse.quote(key,safe=''),
                headers={'User-Agent':'QuantSaaS-macro-breadth-research/1.0'})
            response=None
            for attempt in range(2):
                try:
                    response=opener.open(request,timeout=35);break
                except urllib.error.HTTPError as exc:response=exc;break
                except Exception as exc:
                    if attempt:raise RuntimeError('MACRO_REQUEST_FAILED:'+name+':'+type(exc).__name__) from None
            with response:body=response.read();status=response.code;date=response.headers.get('Date')
            record=dict(series=name,endpoint=endpoint,status=status,source_url=public_url,response_date=date)
        if key.encode() in body:raise ValueError('MACRO_RESPONSE_CONTAINS_CREDENTIAL')
        digest=sha(body);path='raw/'+digest+'.json';atomic_write(folder/path,body)
        record.update(path=path,sha256=digest);requests.append(record)
        if record['status']!=200:raise ValueError('MACRO_HTTP_'+str(record['status']))
        return json.loads(body)

    result=dict(version=1,start=MACRO_START,end=END,collected_at=dt.datetime.now(UTC).isoformat(),
        mode=MODE,historical_pit=False,orders_enabled=False,backtest_run=False,groups=GROUPS,
        local_inventory=local_inventory(),series={},requests=requests)
    for name,group in CATALOG.items():
        try:
            meta=metadata(fetch(name,'series'),name);data=macro_rows(fetch(name,'observations'))
            item=dict(status='AVAILABLE',group=group,metadata=meta,data=data)
            if name=='BAMLH0A0HYM2':
                data,audit=load_credit(DECADE,ARCHIVES);item.update(data=data,archive_audit=audit)
            item['eligibility']=eligibility(name,item['data'],meta)
        except Exception as exc:
            item=dict(status='UNAVAILABLE',group=group,error=type(exc).__name__+':'+str(exc))
        result['series'][name]=item
        print(json.dumps(dict(series=name,status=item['status'],count=item.get('data',{}).get('count')),ensure_ascii=False),flush=True)
    result['content_sha256']=sha(canonical(result))
    path=folder/'manifest.json';atomic_write(path,canonical(result))
    atomic_write(folder/'report.md',report(result).encode('utf-8'))
    load(path)
    print(json.dumps(dict(manifest=str(path),report=str(folder/'report.md'))),flush=True)
    return path


def load(path):
    path=Path(path).resolve()
    try:result=checked_index(path)
    except ValueError:raise ValueError('BREADTH_MANIFEST_HASH_MISMATCH') from None
    if set(result['series'])!=set(CATALOG) or result['mode']!=MODE or result['historical_pit'] is not False:
        raise ValueError('BREADTH_MANIFEST_CONTRACT')
    for r in result['requests']:
        request_identity(r['source_url'],r['series'],r['endpoint'])
        if r['path']!='raw/'+r['sha256']+'.json' or sha((path.parent/r['path']).read_bytes())!=r['sha256']:
            raise ValueError('BREADTH_RAW_HASH_MISMATCH')
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--collect',action='store_true',required=True)
    parser.parse_args();collect()
