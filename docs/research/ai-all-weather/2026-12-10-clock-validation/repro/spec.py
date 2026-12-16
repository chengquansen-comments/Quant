"""The frozen universe, test family and identification rules."""

from pathlib import Path

REV = 'ai-clock-validation@0.1.0'
ROOT = Path('data/local/ai_all_weather/clock_validation')
PRIOR = '6f22f75e3863081fb1e4dd36a071cfc7178b9042'
END = '2026-11-30'
CHECK_NAME = ('应用繁荣','基建繁荣','回报挤压','产能出清')
MACRO = ('复苏','过热','滞胀','衰退')
GROUPS = {
    '生产': ('SOXX','SMH','GRID','XLU','VPU','XLI','DTCR'),
    '应用': ('IGV','SKYY','CLOU','QQQ'),
    '价值': ('ROBO','BOTZ','XLV','IHI','SPY'),
    '治理': ('CIBR','HACK','BUG'),
    '存量经济': ('XLP','XLU','XLV','VTV','USMV'),
    '金融对冲': ('IEF','TLT','GLD','DBC','DBMF','KMLM','SGOV','BIL'),
}
ETFS = tuple(dict.fromkeys(ticker for items in GROUPS.values() for ticker in items))
# Diagnostic sleeves with a fixed representative per duplicated product mechanism.
SLEEVES = {
    '生产': ('SOXX','GRID','XLI','DTCR'), '应用': ('IGV','SKYY'),
    '价值': ('ROBO','IHI','XLV'), '治理': ('CIBR',),
    '存量经济': ('XLP','XLU','XLV','VTV','USMV'), '金融对冲': ('IEF','GLD','DBC','DBMF','BIL'),
}
THEORY = {
    '生产': ('+','+','-','-'), '应用': ('+','分化','-','分化'),
    '价值': ('+','分化','防御','修复'), '治理': ('+','+','防御','分化'),
    '存量经济': ('中性','中性','防御','防御'), '金融对冲': ('宏观驱动','宏观驱动','条件防御','条件防御'),
}
PAIR_GROUPS = {
    'H1_生产应用': (('SOXX','SMH'),('IGV','SKYY')),
    'H2_物理传导': (('GRID','XLU','XLI','DTCR'),('SOXX',)),
    'H3_实体应用': (('ROBO','BOTZ','IHI','XLV'),('IGV','SKYY')),
    'H4_治理对软件': (('CIBR','HACK','BUG'),('IGV','QQQ')),
    'H4_治理对存量': (('CIBR','HACK','BUG'),('XLV','XLP')),
}
DEFENCE=('XLP','XLV','VTV','USMV','IEF','GLD','DBMF','SGOV')
AI_EQUITY=('SOXX','IGV','ROBO','CIBR')
PRICE_PAIRS = (('SOXX','GRID'),('SOXX','XLU'),('SOXX','XLI'),('SOXX','DTCR'),
               ('SOXX','IGV'),('SOXX','ROBO'),('IGV','CIBR'),('SKYY','CIBR'))
FUNDAMENTALS = (
    ('AMZN','cash_capex_intensity','GRID','difference','云厂商公司级现金资本开支强度'),
    ('NVDA','revenue_yoy','XLI','difference','芯片供应商公司级营收增速'),
    ('AWS','segment_sales_yoy','IGV','difference','AWS 分部收入增速'),
    ('Census','btos_business_use','CIBR','difference','同问题口径的企业部署调查'),
    ('AWS','aws_p5_h100_on_demand_price_event','ROBO','level','同款 P5 挂牌降价单例'),
)
HORIZONS = {1:21,3:63,6:126}
PRIMARY_HORIZON = 63
BETA_LOOKBACK = 252
MIN_BETA = 126
MIN_DOWNSIDE = 12
MIN_OOS = 12
MIN_TRAIN = 24
ALPHA = .05
THRESHOLDS = dict(d_pp=1., vacancy_pp=.25, matched_price_pct=10., episodes_per_quadrant=3,
    a_conditional_effect=.01, max_event_share=.50, same_risk_noninferiority_pp=.50,
    historical_costs_bps=[10,30], lead_hist_min=30, industrial_hist_min=24, tail_min=40)
MIN_INCEPTION = {'SMH':'2011-12-20','DBMF':'2019-05-08','KMLM':'2020-12-02','DTCR':'2020-10-29',
                 'XLI':'1998-12-16','XLP':'1998-12-16','VTV':'2004-01-26','USMV':'2011-10-18'}
