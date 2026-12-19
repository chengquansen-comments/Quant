"""Render the local reader and a separately shareable research digest without captions."""
from collections import Counter, defaultdict
from pathlib import Path
import json
import math
import re
import sqlite3
import sys

from build import TOPICS
from cards import CARDS

HERE = Path(__file__).resolve().parent
OUT = Path(sys.argv[1]).resolve() if len(sys.argv)>1 else HERE
CATALOG = json.loads((OUT / "catalog.json").read_text(encoding="utf-8"))
BY_ID = {item["id"]:item for item in CATALOG}
STOP = set("""that with this which what your there about would could thing also then from been going being have think know will when market some just more like people these those other right here okay sort well back bitcoin crypto ethereum time after look even very into than were only where really because much price again make many want first actually them today between does last same come take year before over ever through years everything something maybe guys keep always let's most tell let's seeing still every you're video down they don't it's today talking we're chart little kind understand bottom said mean around their that's week case point once close might side other thing high cryptoverse thanks everyone subscribe jump jumping gonna watching channel premium check give watch talk thumbs sale link description please remember let's better start wait least next percent number sure above below already example happened every sorry different result seen times probably goes coming world another associated possible things just ways said these looks further dollar money doing there call doing makes going only important course themselves cannot himself looking though potentially didn't through coming coming line associated data worth wait quite moved move moving markets here couple cryptos today another live appreciate trying sorry four five while enough long short months much term doesn't""".split())


def keywords():
    # Sparse vectors of distinctive terms for finding similar episodes.
    freq = Counter()
    tokens = re.compile("[a-z]{4,}")
    vectors = {}
    for i in range(max(m["group"] for m in CATALOG)+1):
        js = (OUT/"data"/f"{i}.js").read_text(encoding="utf-8")
        for vid, segments in json.loads(js.partition("=")[2].removesuffix(";\n")).items():
            m=BY_ID[vid]
            if m["duration"] and m["words"] < 0.6*m["duration"] and "语音稀疏" not in m["flags"]:
                m["flags"].append("语音稀疏")
            m["review"] = any(t in m["flags"] for t in ("原语种待核","转译轨","语音稀疏","尾段待核"))
            m["promo"] = sum(s[3] for s in segments)
            if m["review"]:
                m["related"]=[]
                continue
            counts = Counter(w for _,_,text,promo in segments if not promo
                             for w in tokens.findall(text.lower()) if w not in STOP)
            for word in tokens.findall(m["title"].lower()):
                if word not in STOP:
                    counts[word] += 6
            freq.update(counts.keys())
            vectors[vid]=counts
    postings=defaultdict(list)
    for vid,counts in vectors.items():
        weights=Counter({w:(1+math.log(n))*math.log(len(vectors)/freq[w])
                         for w,n in counts.items() if 4<=freq[w]<=len(vectors)*0.35})
        top=weights.most_common(18)
        norm=math.sqrt(sum(v*v for _,v in top)) or 1
        vectors[vid]={w:v/norm for w,v in top}
        for w,value in vectors[vid].items():
            postings[w].append((vid,value))
    for vid,weights in vectors.items():
        scores=Counter()
        for w,weight in weights.items():
            for other,value in postings[w]:
                if other!=vid:
                    scores[other]+=weight*value
        BY_ID[vid]["related"]=[k for k,v in scores.most_common(4) if v>=0.26]


def clock(second):
    return f"{second//60:02d}:{second%60:02d}"


def render():
    keywords()
    with sqlite3.connect(OUT/"library.sqlite3") as database:
        database.executemany("UPDATE videos SET flags=? WHERE id=?",
                             ((" ".join(m["flags"]),m["id"]) for m in CATALOG))
    (OUT/"catalog.json").write_text(json.dumps(CATALOG,ensure_ascii=False,indent=1),encoding="utf-8")
    cards=[]
    with sqlite3.connect((OUT/"library.sqlite3").as_uri()+"?mode=ro",uri=True) as db:
        year_counts=Counter(m["date"][:4] for m in CATALOG)
        phrases={}
        for phrase in ["lengthening cycles","diminishing returns","bull market support band",
                       "net liquidity","bitcoin dominance","risk metric","social risk","dynamic dca"]:
            matches=db.execute("SELECT date FROM videos WHERE id IN "
                               "(SELECT video_id FROM passages WHERE passages MATCH ?)",('"'+phrase+'"',))
            phrases[phrase]=Counter(row[0][:4] for row in matches)
        for key,title,english,aliases,summary,context,limit,status,anchors in CARDS:
            refs=[]
            for vid,second,label,note in anchors:
                m=BY_ID[vid]
                assert not m["flags"] and 0<=second<m["duration"]
                start,end=db.execute("select first_row,last_row from spans where video_id=?",(vid,)).fetchone()
                seq=db.execute("select seq from passages where rowid between ? and ? and start_ms<=? and end_ms>=? order by abs(start_ms-?) limit 1",
                               (start,end,second*1000+2000,second*1000-2000,second*1000)).fetchone()[0]
                refs.append(dict(id=vid,date=m["date"],title=m["title"],sec=second,label=label,note=note,seq=seq))
            cards.append(dict(key=key,title=title,english=english,aliases=aliases,summary=summary,
                              context=context,limit=limit,status=status,refs=refs))
    stats=dict(videos=len(CATALOG),hours=round(sum(m["duration"] for m in CATALOG)/3600),
               passages=sum(m["paragraphs"] for m in CATALOG),words=sum(m["words"] for m in CATALOG),
               review=sum(m["review"] for m in CATALOG),promo=sum(m["promo"] for m in CATALOG),
               speakers=sum("发言人待核" in m["flags"] for m in CATALOG),
               untitled=sum(not m["topics"] for m in CATALOG),
               dates=[min(m["date"] for m in CATALOG),max(m["date"] for m in CATALOG)])
    themes={k:{"name":name,"count":sum(k in m["topics"] for m in CATALOG),
               "primary":sum(m["topics"][:1]==[k] for m in CATALOG)}
            for k,(name,terms) in TOPICS.items()}
    pack=dict(stats=stats,themes=themes,cards=cards,year_counts=year_counts,phrases=phrases)
    digest=OUT/"digest"
    digest.mkdir(exist_ok=True)
    (digest/"research.json").write_text(json.dumps(pack,ensure_ascii=False,indent=2),encoding="utf-8")
    template=(HERE/"reader.html").read_text(encoding="utf-8")
    for target,library in [(OUT/"index.html",CATALOG),(digest/"Cowen-CRL.html",[])]:
        data=json.dumps(dict(**pack,library=library),ensure_ascii=False,separators=(",",":"))
        target.write_text(template.replace("__CRL_DATA__",data.replace("<","\\u003c")),encoding="utf-8")
    refs=[ref for card in cards for ref in card['refs']]
    lines=["# Benjamin Cowen 研究手册 · CRL v1.0","",
           f"根据 {stats['videos']:,} 期节目的英文字幕整理。首期为 2019 年 9 月 20 日，末期为 2026 年 12 月 10 日。"
           f"下文的 {len(cards)} 张卡选取 {len(set(r['id'] for r in refs))} 期节目的 {len(refs)} 个时间点，供读者回到当时的讨论。",
           "", "## 从三个问题开始", "",
           "- 周期延长与收益递减能否分别检验？先读市场周期的两张卡。2022 年的修正涉及计时起点。",
           "- 如何比较新旧风险图？先核对风险指标名称和版本。社交风险的输入在 2026 年增加了两项。",
           "- 动态定投只有一个阈值吗？2020 年的节目已经讨论了多个版本，2026 年的回顾要与原始讨论一起看。",
           "", "## 主题分布", "",
           "| 主题 | 主标签期数 | 任意标签期数 |", "|---|---:|---:|"]
    for k,t in themes.items():
        lines.append(f"| {k} {t['name']} | {t['primary']} | {t['count']} |")
    lines.extend(["",f"每期最多三个自动标签，右列允许重叠。{stats['untitled']} 期缺少足够的主题线索，保留待复核。"
                  "期数衡量内容覆盖，不代表观点可信度或独立预测次数。",""])
    years=sorted(year_counts)
    lines += ["## 跨年检索","",
              "下表统计清洗后段落中出现指定英文短语的节目数，每期每个短语最多计一次。"
              "包含访谈和质量待核节目。跨段断开的短语、拼写差异及同义表达可能漏计。首尾年份只覆盖部分月份。","",
              "| 英文短语 | "+" | ".join(years)+" | 总计 |",
              "|---|"+"---:|"*(len(years)+1)]
    for phrase,hits in [("全部节目",year_counts),*phrases.items()]:
        lines.append("| "+phrase+" | "+" | ".join(str(hits[y]) for y in years)+f" | {sum(hits.values())} |")
    lines += ["", "例如，2023 至 2025 年间，周期延长的英文短语没有命中，收益递减仍有 73 期命中。"
              "频次变化是找材料的线索。判断他是否改变看法，需再核对下方对应的原话与计时定义。",""]
    for k,t in themes.items():
        lines += [f"## {k} {t['name']}",""]
        for card in cards:
            if card["key"]!=k:
                continue
            lines += ["### "+card["title"],"",card["summary"],"",card["context"],"",
                      "**研究口径与限制**　"+card["limit"],""]
            for ref in card["refs"]:
                date=ref["date"]
                lines.append(f"- {date[:4]}-{date[4:6]}-{date[6:]} · {ref['label']}　{ref['note']} "
                             f"[{ref['title']} · {clock(ref['sec'])}](https://www.youtube.com/watch?v={ref['id']}&t={ref['sec']}s)")
            lines.append("")
    lines += ["## 范围与复核","",
              f"2026 年 12 月 11 日目录共 3,242 期，收录 3,135 期，约 {stats['hours']:,} 小时。"
              "未收录的 107 期中，97 期未发现英文轨，9 期受限流影响，1 期未检出有效字幕。",
              "",f"清洗后共 {stats['passages']:,} 段。按相邻画面中的重复行去除滚动重叠，保留口语、原始措辞和段落时间。"
              f"{stats['promo']:,} 段命中订阅或推广提示。{stats['speakers']} 期因直播或标题特征标记为发言人待核。"
              f"{stats['review']} 期有语种、语音密度或尾段覆盖疑点，默认从阅读器检索结果隐藏。",
              "", "卡片的口径与限制包含整理者提出的验证方法。字幕中的数字、专有名词和依赖图表的描述仍需对照原视频。"
              "讨论日期按频道上传日记录，多个时期的陈述分别保留。未对预测胜率、投资收益或因子有效性作实证判断。",""]
    (digest/"handbook.md").write_text("\n".join(lines),encoding="utf-8")
    print(stats)


if __name__=="__main__":
    render()
