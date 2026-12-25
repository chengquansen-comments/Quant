"""Post-hoc portability diagnostics. Exposure match by de-risking the larger path only."""
from .z8_jf_early_r3 import *
from .z8_jf_forward import PLAN,JF
from .z3_downrisk_report import table
from tools.data_center.storage import canonical,atomic_write
ALL='+'.join(assets1)
labels=dict(zip(paths,['195＋355','J01','J10','J11']))
def study():
    ref={q.name:verified(q)for q in [DIR,OUT,EARLY,root,home]}
    a=data(OUT,'metrics');e=data(EARLY,'early')
    z=np.load(OUT/'paths.npz');ds=z['dates'].tolist()
    ix={(r['cost'],r['change'],r['key']):i for i,r in enumerate(a)}
    out=[];yrs=[]
    assert len(ix)==len(a)==48 and len(e)==24
    tags=list(dict.fromkeys(r['change']for r in a))
    for c,h,k,b0 in product(cost,tags,paths[1:],[style,j1]):
        if k==b0:continue
        i,j=ix[c,h,k],ix[c,h,b0]
        y,b=z['nav'][[i,j]];g,f=z['gross'][[i,j]]
        r=min(g.mean(),f.mean())/max(g.mean(),f.mean())
        yy,bb=y,b
        scale=du.u.r.g.p.dyn.prior.scale
        if g.mean()>f.mean():yy=scale(y,g,du.u.COST[c],r)[0]
        else:bb=scale(b,f,du.u.COST[c],r)[0]
        metric=lambda u:gate.engine.nav_stats(u,ds)['calmar']
        d=np.log(y/b)
        events={ds[l]:float(d[t]-d[l])for l,t in groups()}
        assert abs(sum(events.values())-d[-1])<1.e-8
        st=gate.concentration(events)
        w={f'w{n}{s}':gate.windows(ds,y,b,n,s=='R')['wins'] for s in ('L','R')for n in (126,252)}
        out.append(dict(cost=c,basket=h,key=labels[k],base=labels[b0],gain=float(a[i]['cagr'])-float(a[j]['cagr']),
            ddchange=float(a[i]['dd'])-float(a[j]['dd']),ratio=r,matched_return=yy[-1]/bb[-1]-1,matched_calmar=metric(yy)-metric(bb),
            matched=bool(yy[-1]>bb[-1] and metric(yy)>metric(bb)),**w,**st,
            ex_best=np.expm1(d[-1]-max(events.values())),ex_top3=np.expm1(d[-1]-sum(sorted(events.values())[-3:]))))
    with np.load(EARLY/'paths.npz')as early:
        days=early['dates'].tolist()
        for i,q in enumerate(e):
            v=early['nav'][i]
            for yr in sorted({u[:4]for u in days[1:]}):
                ids=[j for j,u in enumerate(days[1:])if u[:4]==yr]
                yrs.append(dict(cost=q['cost'],key=q['key'],basket=q['change'],year=yr,ret=v[ids[-1]+1]/v[ids[0]]-1))
    rowsave(OUT,'portability.csv',out);rowsave(OUT,'earlier_years.csv',yrs)
    att=[]
    for c,h in product(cost,tags):
        i,j=ix[c,h,j1],ix[c,h,style]
        def parts(m):
            y=z['nav'][m];r=np.diff(y)/y[:-1]
            k=np.divide(np.log1p(r),r,out=np.ones_like(r),where=r!=0)
            return (z['legs'][m]/y[:-1,None])*k[:,None]
        dif=parts(i)-parts(j)
        for l,t in groups():
            p=dif[l:t].sum(0);total=np.log((z['nav'][i,t]/z['nav'][i,l])/(z['nav'][j,t]/z['nav'][j,l]))
            assert abs(total-p.sum())<1.e-9
            att.append(dict(basket=h,cost=c,start=ds[l],end=ds[t],log_diff=total,crypto=p[0],v7=p[1],third=p[2]))
    rowsave(OUT,'events_j01.csv',att)
    return ref,a,e,out,yrs,tags,att
def render():
    refs,a,e,out,yrs,tags,att=study()
    plan=read_json(PLAN)
    pct=lambda v:f'{float(v):.2%}'
    pp=lambda v:f'{float(v)*100:+.2f}'
    name=lambda h:{'orig':'原篮子',ALL:'四项同换'}.get(h,h)
    desc=['原组合在 2021-10-06 至 2026-12-10 依同一账本复现。10 万 USDT 起步，复利，主压单边成本 10 / 30 基点。只替换第三仓的四个长历史代理，LLY、GLD、SLV、BNO 依次对应 VHT、PHYS、GLTR、USL。其余两项与加密、V7 核心不变。先逐项再同时替换，六组篮子共享一段历史。',
        'J01 在五种替换下对 195＋355 的年化与逐日最大回撤均改善，两档成本同平均敞口下终值与共同收盘 Calmar 也都更高。四项同换后，同敞口终值优势为 8.13% / 8.99%。主成本 126 期正倒排同时过线的只有 1/5。J10、J11 两档同敞口直接挑战 J01 均为 0/5。两者保留作库存保护和分配方式的对照。',
        '六组双成本共十二条 J01 增量路径的最大贡献均来自 2025-08-13 至 2025-11-26。四项同换后，主成本该段相对对照的对数收益差为 +6.24 个百分点，V7 贡献 +6.62，加密 −0.32，第三仓 −0.07。按日将三仓净损益除以期初权益，再按 log(1+r)/r 分配并求差。分项舍入可能造成差异。第三仓替换无法独立验证这段 V7 收益。',
        '四项同换后前三段占正贡献 62.20% / 60.50%，仍超 60%。扣除前三段对数贡献，剩余相对终值为 +6.39% / +7.31%。这里保留实际路径状态，未撤销交易重跑。前轮同族八块 PBO 52.86% 仍超过 20%。新检验没有消除旧失败，也未重新授予 DSR、邻域、延迟、原生成交或独立样本外通过资格。',
        '早期仅测第三仓。2015-01-02 至 2021-10-05，固定最高 50% 新目标，旧仓漂移和未退出库存继续占用。195 对照 169 使用相同选择框架，169 不加 195 的过热暂停。六组双成本下 195 年化全部较低。仅换 VHT 时回撤也更深。原篮子与四项同换的 195 主成本均有六个盈利年度片段，2021 只计至 10 月 5 日。完整双核心的 252 日预热和分钟执行数据无法延伸至该早期区间。',
        'DGL 日线接口返回 404，在读取策略结果前改用 PHYS 并重新冻结。早期单测两次因旧仓漂移断言及 169 接口不兼容中止，保留三份失败记录。代理按可用历史选择，存在幸存者偏差。资产迁移、逐年、分组贡献与匹配均为历史检验，未新增独立行情。',
        'Z8.JF01 已于 2026-12-25 冻结，初始前瞻记录 0。纽约 12 月 24 日仅预热。12 月 28 日起每个共同收盘开出四组双成本目标，首日空库存不记收益。按纽约常规收盘与 UTC 20:00 的较晚者决定，次日北京时间 08:00 前封存。加密分钟量与资金费模拟，V7 用日净损益，第三仓按次日开盘代理。库存取已模拟成交量。若上游缺失或超时，保留缺口，禁止追填。',
        '每 126 个收益日核查一次，252 日复核完整窗口，1008 个收益日为本批终点。届时仍须通过同敞口、延迟、事件撤销和全族门槛。继续观察 J01、J10、J11，暂停同窗调参。正式 Z3、V18 和交易权限不变。']
    assert all(q['best']=='2025-08-13'and q['top3']>.60 and q['matched'] and q['ddchange']<0 and q['gain']>0 for q in out if q['key']=='J01')
    assert not any(q['matched']for q in out if q['base']=='J01')
    assert all(float(e[i]['cagr'])<float(e[i+1]['cagr']) for i in range(0,len(e),2))
    title='J01 能否跨资产保留收益优势'
    numeric=lambda q,k:f'{float(q[k]):.2f}'
    def rows(h,c):
        v=[q for q in a if q['change']==h and q['cost']==c]
        return [[labels[q['key']],pct(q['cagr']),pct(q['dd']),f"{float(q['end'])/1.e4:,.1f}",numeric(q,'calendar_calmar'),numeric(q,'sharpe'),numeric(q,'sortino'),q['runs20'],q['days20'],q['duration'],pct(q['es95']),pct(q['capture']),pct(q['gross']),numeric(q,'total_turn')] for q in v]
    versions0=[*versions.values(),*[q['variant']for q in e[:2]],*plan['variants'].values()]
    md=['# '+title,'','## 四项同换的组合结果','','|策略|年化 主 / 压|逐日最大回撤 主 / 压|','|---|---:|---:|']
    for r,s in zip(rows(ALL,'main'),rows(ALL,'stress')):md.append(f'|{r[0]}|{r[1]} / {s[1]}|{r[2]} / {s[2]}|')
    md+=['','## 结论与限制','',*sum(([s,'']for s in desc),[]),'## 配置与版本','']+['- '+v for v in versions0]
    md+=['','## 运行','', '在具备上游冻结输入及原中止记录的工作区，依次运行 python -B -m tools.soxs_template.模块名，模块为 z8_jf_inputs_r2、z8_jf_transfer、z8_jf_early_r3、z8_jf_report。冻结源数据须保持原路径与摘要。保留原中止协议供追溯。前瞻已登记，仅用 z8_jf_forward status、capture、check，禁止重新起算。']
    atomic_write(OUT/'report.md',('\n'.join(md)+'\n').encode())
    state=dict(id=plan['id'],objective=title,history=refs,accepted='保留J01观察，停止同窗调参',rejected='J10和J11不足以取代J01，资产替换不能解决V7行情集中',observations=desc,versions=versions0,initial_forward=0,plan=digest(PLAN),next='核查新的双核心换仓和强趋势中，已成交库存及分腿增量能否分散。',orders_enabled=False)
    atomic_write(OUT/'state.json',canonical(state))
    doc='''<!doctype html><html lang="zh"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>J01 · 跨资产复核与前瞻</title>
<style>body{max-width:1170px;margin:auto;padding:4vw;color:#153445;background:#f5f7fa;font:16px/1.7 system-ui}header{background:#102f42;color:white;padding:28px;border-radius:14px}h1{font-size:clamp(23px,4vw,37px);margin:.4em 0}h2{margin-top:1.7em}b{color:#087a74}p{max-width:94ch}select,button{font:inherit;background:white;color:#123848;padding:6px;border:1px solid #9db7c5;border-radius:7px;margin:4px}button[aria-pressed=true]{background:#006e6a;color:white}div{overflow:auto}table{border-collapse:collapse;background:white;font:14px/1.6 system-ui;font-variant-numeric:tabular-nums;white-space:nowrap;width:100%}td,th{padding:9px;border-bottom:1px solid #dfebed;text-align:right}th{background:#deebf0}td:first-child,th:first-child{text-align:left;position:sticky;left:0;background:#ebf4f4}tr:hover{background:#f4fbf7}small{color:#566678}summary{cursor:pointer}section{margin:15px 0}strong{color:#ffc568}</style>
<header>Z8 · 2026-12-25　/　历史迁移与前瞻登记<h1>'''+title+'''</h1>替换后仍有增量。<strong>十二条路径都依赖同一个最大贡献区间。</strong> 暂不晋升。</header>'''
    doc+='<p>'+desc[0]+'</p><h2>01　完整组合与配对检验</h2><label>第三仓 <select id="basket">'+''.join(f'<option value="{i}"'+(' selected'if h==ALL else '')+'>'+name(h)+'</option>'for i,h in enumerate(tags))+'</select></label><button onclick="flip(0)">主成本</button><button onclick="flip(1)">压力成本</button>'
    for h,c in product(tags,cost):
        v=[q for q in out if (q['basket'],q['cost'])==(h,c)]
        doc+='<section'+(''if (h,c)==(ALL,'main')else ' hidden')+'>'+table('方案 年化 日历回撤 终值万U Calmar Sharpe Sortino ≥20%次数 ≥20%天数 水下期 ES95 上涨捕获 总敞口 年换手倍',rows(h,c))
        doc+='<small>日历权益算最大回撤和 Calmar，最长水下期按日历日计，ES95 按共同收盘收益计。上涨捕获沿用原 Z3 对照。下表匹配项为相对终值变化和共同收盘 Calmar 差。胜场按正排 / 倒排列示。</small>'
        doc+=table('候选 对照 匹配终值 匹配Calmar 126期/10 252期/5 最大段 前三段 有效正段 去前三终值',[[q['key'],q['base'],pct(q['matched_return']),numeric(q,'matched_calmar'),f"{q['w126L']} / {q['w126R']}",f"{q['w252L']} / {q['w252R']}",pct(q['top1']),pct(q['top3']),numeric(q,'effective'),pct(q['ex_top3'])]for q in v])
        doc+='<details><summary>J01 相对 195＋355 各段对数收益贡献差，单位为百分点</summary>'+table('起点 终点 加密 V7 第三仓 合计',[[q['start'],q['end'],*[pp(q[t])for t in ('crypto','v7','third','log_diff')]]for q in att if (q['basket'],q['cost'])==(h,c)])+'</details></section>'
    doc+='<p>'+desc[1]+'</p><p>'+desc[2]+'</p><p>'+desc[3]+'</p><h2>02　早期市场的第三仓</h2><p>'+desc[4]+'</p>'
    doc+=table('篮子 方案 年化主 年化压 回撤主 回撤压',[[name(h),k,*[pct(next(q[t] for q in e if (q['change'],q['key'],q['cost'])==(h,k,c)))for t,c in product(['cagr','dd'],cost)]]for h,k in product(tags,['195','169'])])
    doc+='<p>'+desc[5]+'</p><h2>03　只读前瞻</h2><p>'+desc[6]+'</p><p>'+desc[7]+'</p><details><summary>独立版本</summary>'+'<br>'.join(versions0)+'</details>'
    doc+='''<script>const box=document.getElementById('basket');let n=0;function flip(k){n=k;document.querySelectorAll('section').forEach((s,i)=>s.hidden=i!==2*Number(box.value)+n);document.querySelectorAll('button').forEach((b,i)=>b.setAttribute('aria-pressed',i===n))}box.onchange=()=>flip(n);flip(0)</script></html>'''
    dest=cat(OUT)/'J-forward.html'
    atomic_write(dest,doc.encode())
    atomic_write(dest.with_suffix('.binding.json'),canonical(dict(sources=refs,plan=digest(PLAN),html=digest(dest),renderer=digest(Path(__file__)),files={n:digest(OUT/n)for n in ('report.md','state.json','portability.csv','events_j01.csv','earlier_years.csv')})))
    print(dest)
if __name__=='__main__':render()
