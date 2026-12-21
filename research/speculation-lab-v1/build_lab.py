"""Build a self-contained local reader, transcript index and a shareable digest."""
import csv
import hashlib
import html
import io
import json
import re
import sqlite3
import sys
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

from notes import CARDS, TOPICS

ROOT = Path(__file__).resolve().parent
TABS = ("videos", "shorts", "streams")
STATUS = {"members":"会员条目", "saved":"中文文稿", "no_zh":"未取得中文轨",
          "network_error":"请求出错", "metadata_error":"来源待核", "rate_limited":"请求限流",
          "unavailable":"无法访问", "empty_vtt":"字幕无有效内容", "pending":"等待采集"}
CLOCK = re.compile(r"(?m)^((?:\d+:)?\d\d:\d\d\.\d{3}) --> ((?:\d+:)?\d\d:\d\d\.\d{3})[^\n]*\n")
PROMO = re.compile(r"置顶评论|频道会员|优惠链接|申请表格|我的推广|关注我的|订阅按钮|点[击个]订阅|赞助商|插播一条|限时优惠|注册[链领]|邀请码")
PATTERNS = {k:re.compile(v[1],re.I) for k,v in TOPICS.items()}
PROFILES = {
    "Qullamaggie":"qullamaggie|kristjan|瑞典交易员|克里斯蒂安",
    "Minervini":"minervini|米内尔维尼", "J Law":r"j\s*law",
    "Fabio":"fabio|法比奥", "BNF":"bnf|小手川隆", "CIS":r"\bcis\b",
    "Larry Williams":r"\blarry\b|拉里威廉", "半木夏":"半木夏|半神\\s*macd",
    "Bit 浪浪":r"bit\s*浪浪|比特浪浪", "Umar Ashraf":"umar|乌马尔",
    "Ross Cameron":"cameron|卡梅伦", "Alex Temiz":"temiz|胡子哥",
    "Flight":"flight", "Candace Lau":"candace|坎迪斯", "Bruni":"bruni|gianluca",
    "Choruko":"choruko", "Mr. T":r"mr\.\s*t\b", "老恶魔":"老恶魔",
    "Chris Creamer":"creamer", "Domer":"domer", "Théo":"théo", "段永平":"段永平",
    "David Trullás":"trullás|西班牙交易员 david", "韩奉镐":"韩奉镐", "Steven Dux":"steven dux",
}


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


GUIDE=read(ROOT/"guide.json")


def clock(s):
    return f"{s//60:02d}:{s%60:02d}"


def stamp(s):
    values = s.split(":")
    return int(round(float(values[-1])*1000))+int(values[-2])*60000+(int(values[0])*3600000 if len(values)==3 else 0)


def parse(raw, auto):
    content=raw.decode("utf-8-sig").replace("\r\n","\n")
    if not content.startswith("WEBVTT"):
        raise ValueError("Invalid WebVTT")
    previous=[]
    end=-1000
    for block in re.split(r"\n[ \t]*\n",content):
        match=CLOCK.search(block)
        if not match:
            continue
        start,finish=map(stamp,match.groups())
        text=html.unescape(re.sub(r"<[^>]+>","",block[match.end():]))
        lines=[" ".join(line.split()) for line in text.splitlines() if line.strip()]
        if not lines or finish<=start:
            continue
        new=lines
        if auto and start<=end+150:
            for n in range(min(len(previous),len(lines)),0,-1):
                if previous[-n:]==lines[:n]:
                    new=lines[n:]
                    break
        previous,end=lines,finish
        if new:
            yield start,finish," ".join(new)


def paragraphize(cues):
    group=[]
    size=0
    for start,end,text in cues:
        if group and (size>=145 or start-last>2800 or
                      (size>=68 and (group[-1].endswith(("。","？","！")) or
                                     re.match(r"(第[一二三四五六七八九]|接下来|所以|但是|如果|比如|举个例子|再看|最后)",text)))):
            yield first,last," ".join(group)
            group=[]
            size=0
        if not group:
            first=start
        group.append(text)
        last=end
        size+=len(text)
    if group:
        yield first,last," ".join(group)


def classify(title,spans):
    head=title.split("#",1)[0]
    counts=Counter()
    first={}
    for key,pattern in PATTERNS.items():
        labels={m.group().lower() for m in pattern.finditer(head)}
        passages=[i for i,(_,_,t) in enumerate(spans) if pattern.search(re.sub(r'\s+','',t))]
        if passages:
            first[key]=passages[0]
        if labels or len(passages)>=max(2,len(spans)**.5*.6) or (len(spans)<=3 and passages):
            counts[key]=min(2,len(labels))*8 + len(passages)**.7
    keys=[key for key,score in counts.most_common(3) if score>=max(counts.values())*.27]
    if not keys and spans:
        keys=list(first)[:1]
    people=[person for person,pattern in PROFILES.items() if re.search(pattern,head,re.I)]
    return keys,people,first.get(keys[0],0) if keys else 0


def synopsis(row):
    if row["status"]=="members":
        return ""
    paragraphs=[]
    for line in row.get("description","").splitlines():
        line=line.strip()
        if re.search(r"https?://|订阅后|免责声明|元标签|优惠链接|推荐码|邀请码|^#|课程链接|联系我|^《量化秘境",line,re.I):
            break
        if line:
            paragraphs.append(line)
    return "\n".join(paragraphs)[:550]


def link_shorts(videos):
    def leading_text(v):
        return re.sub(r"[^a-z0-9\u4e00-\u9fff]","",v["intro"].lower())[:48]

    by_intro=defaultdict(list)
    for v in videos.values():
        if v["kind"]=="常规视频" and v["spans"] and len(leading_text(v))==48:
            by_intro[leading_text(v)].append(v["id"])
    for v in videos.values():
        matches=by_intro.get(leading_text(v),[])
        if v["kind"]=="Shorts" and len(matches)==1:
            v["related"]=matches[0]


def records():
    seen=set()
    for tab in TABS:
        for item in read(ROOT/(tab+".json")):
            vid=item["id"]
            if vid in seen:
                continue
            assert re.fullmatch("[-_a-zA-Z0-9]{11}",vid)
            seen.add(vid)
            path=ROOT/"state"/(vid+".json")
            if not path.exists():
                if "--preview" not in sys.argv:
                    raise RuntimeError(f"Incomplete catalog: {vid}")
                continue
            row=read(path)
            assert row["id"]==vid and row["url"]=="https://www.youtube.com/watch?v="+vid
            yield row


def extract(row,txt):
    vid=row["id"]
    spans=[]
    digest=""
    flags=[]
    if row["status"]=="saved":
        raw=(ROOT/"vtt"/(vid+".vtt")).read_bytes()
        digest=hashlib.sha256(raw).hexdigest()
        spans=list(paragraphize(parse(raw,row["source"]=="automatic_captions")))
        if not spans or any(a>=b or not text.strip() for a,b,text in spans):
            raise ValueError("Invalid cues for "+vid)
        if row["duration"] and spans[-1][1] < row["duration"]*800:
            flags.append("尾段待核")
        if row["source"]=="automatic_captions":
            flags.append("自动字幕")
        (txt/(vid+".txt")).write_text("\n\n".join(t for _,_,t in spans)+"\n",encoding="utf-8")
    if re.search("访谈|专访|对话|采访实录",row["title"]):
        flags.append("多人语境")
    topics,people,first=classify(row["title"],spans)
    short_title=""
    if vid in GUIDE and spans:
        main,short_title=GUIDE[vid]
        topics=[main]+[k for k in topics if k!=main][:2]
        first=next((i for i,(_,_,body) in enumerate(spans) if PATTERNS[main].search(body)),first)
    d=row["date"]
    if d:
        d=date.fromisoformat(f"{d[:4]}-{d[4:6]}-{d[6:]}").isoformat()
    return dict(id=vid,kind=row["kind"],title=row["title"],guide=short_title,date=d,intro=synopsis(row),
                duration=row["duration"],status=row["status"],language=row.get("lang",""),
                topics=topics,people=people,flags=flags,first=first,paragraphs=len(spans),
                characters=sum(len(t.replace(" ","")) for _,_,t in spans),sha256=digest,
                attempts=row.get("attempts",0),spans=spans)


def ground(video,second):
    # Anchor time points are rounded down to whole seconds in the video player.
    spans=video["spans"]
    assert spans and 0<=second<=video["duration"]
    i=min(range(len(spans)),key=lambda j:max(spans[j][0]-second*1000,second*1000-spans[j][1],0))
    if not spans[i][0]-3500<=second*1000<=spans[i][1]+3500:
        raise ValueError((video["id"],second))
    return i


def make_cards(videos):
    cards=[]
    for key,title,scope,source,idea,rule,risk,audit,anchors in CARDS:
        refs=[]
        for vid,second,label,point in anchors:
            video=videos[vid]
            refs.append(dict(id=vid,sec=second,date=video["date"],seq=ground(video,second),
                             label=label,point=point))
        cards.append(dict(key=key,title=title,scope=scope,source=source,idea=idea,
                          rule=rule,risk=risk,audit=audit,refs=refs))
    return cards


def build_index(out,videos,cards):
    path=out/"library.tmp"
    if path.exists():
        raise FileExistsError(path)
    with sqlite3.connect(path) as db:
        db.executescript("""
        CREATE TABLE videos(id TEXT PRIMARY KEY,title TEXT,date TEXT,kind TEXT,status TEXT,topics TEXT,people TEXT,intro TEXT,related TEXT,guide TEXT);
        CREATE VIRTUAL TABLE passages USING fts5(id UNINDEXED,seq UNINDEXED,start_ms UNINDEXED,end_ms UNINDEXED,
                                                  promo UNINDEXED,body,tokenize='trigram');
        CREATE TABLE cards(title TEXT PRIMARY KEY,topic TEXT,content TEXT);
        CREATE TABLE evidence(title TEXT,id TEXT,seconds INTEGER,paragraph INTEGER,point TEXT);
        """)
        for vid,v in videos.items():
            db.execute("INSERT INTO videos VALUES (?,?,?,?,?,?,?,?,?,?)",
                       (vid,v["title"],v["date"],v["kind"],v["status"]," ".join(v["topics"]),"、".join(v["people"]),v["intro"],v.get("related"),v["guide"]))
            db.executemany("INSERT INTO passages VALUES (?,?,?,?,?,?)",
                           ((vid,i,a,b,bool(PROMO.search(t)),t) for i,(a,b,t) in enumerate(v["spans"])))
        for c in cards:
            db.execute("INSERT INTO cards VALUES (?,?,?)",(c["title"],c["key"],json.dumps(c,ensure_ascii=False)))
            db.executemany("INSERT INTO evidence VALUES (?,?,?,?,?)",
                           ((c["title"],r["id"],r["sec"],r["seq"],r["point"]) for r in c["refs"]))
        db.execute("INSERT INTO passages(passages) VALUES('integrity-check')")
        assert db.execute("PRAGMA quick_check").fetchone()==("ok",)
        assert db.execute("select count(*) from passages").fetchone()[0]==sum(v["paragraphs"] for v in videos.values())
        assert db.execute("select count(*) from passages where passages match '收盘价'").fetchone()[0]>0
    db.close()
    path.replace(out/"library.sqlite3")


def link(vid,sec):
    return f"https://www.youtube.com/watch?v={vid}&t={sec}s"


def handbook(pack):
    stats=pack["stats"]
    lines=["# 投机实验室研究手册 · 第一版","",
           f"整理对象为 [投机实验室 / Speculation Lab](https://www.youtube.com/@speculation) 的中文主频道。"
           f"本次目录有 {stats['total']} 期，取得 {stats['saved']} 份有效中文文稿。"
           f"以下 {stats['cards']} 张卡来自 {stats['sources']} 期重点节目的 {stats['refs']} 个时间点。","",
           "## 先读这三组差异","",
           "1. **同名，信号定义不同。** 半神 MACD 的三个柱谷与 David 案例里的三类背离证据，不能混记为同一个信号。",
           "2. **同一个位置，方向取决于路径。** Fabio 案例中，在价值区外被接受与突破失败后回到区间，会导向相反的交易设想。",
           "3. **同一策略，比较基准改变结论。** 外包线重测换掉了入场条件，保留了原先的退出方式。节目称对照组也有接近八成的胜率，值得单独核对退出对胜率的贡献。","",
           "## 阅读口径","",
           "每张卡记录节目中的做法、会使判断失效的条件和整理者提出的复核办法。人物故事、业绩数字与历史测试按节目转述记录，尚未独立复算。"
           "相同交易员的多期讲解和 Shorts 可能重复同一笔交易。时间来自本地字幕，部分内容需结合画面核对。","",
           "| 栏目 | 目录 | 有中文文稿 | 会员条目 | 其他未收录 |","|---|---:|---:|---:|---:|"]
    for kind,group in stats["kinds"].items():
        lines.append(f"| {kind} | {group['total']} | {group['saved']} | {group['members']} | {group['other']} |")
    lines+=["", f"取得的文稿共约 {stats['hours']} 小时，整理为 {stats['paragraphs']:,} 段，保留起止时间。"
            f"另有 {stats['intros']} 期取得节目简介，缺少中文文稿。"
            f"按简介开头匹配到 {stats['related']} 条与常规视频相关的 Shorts。关联只用于导航，短片与长片的证据不合并计数。","",
            "各主题可重叠。下面的计数只包含已取得文稿的节目。常规视频以编辑导读确定主类，补充标签由关键词匹配产生。日期按上传日记录，链接可直接跳至讲解处。","",
            "## 主题导航","", "| 研究主题 | 知识卡 | 相关文稿 |","|---|---:|---:|"]
    for key,theme in pack["themes"].items():
        name=theme["name"]
        lines.append(f"| [{name}](#{name}) | {sum(c['key']==key for c in pack['cards'])} | {theme['count']} |")
    lines.append("")
    for key,theme in pack["themes"].items():
        lines += ["## "+theme["name"],"",f"主题标签覆盖 {theme['count']} 期。",""]
        for c in pack["cards"]:
            if c["key"]!=key:
                continue
            lines += ["### "+c["title"],"",c["scope"]+" · "+c["source"],"",c["idea"],"",c["rule"],"",
                      "**容易误读的地方**　"+c["risk"],"","**复核方法**　"+c["audit"],""]
            for r in c["refs"]:
                lines.append(f"- {r['label']}　{r['point']} [{r['date']} · {clock(r['sec'])}]({link(r['id'],r['sec'])})")
            lines.append("")
    return "\n".join(lines)


def build():
    out=ROOT/("preview" if "--preview" in sys.argv else "SL-v1.0")
    digest=out/"digest"
    txt=out/"text"
    for folder in (txt,digest):
        folder.mkdir(exist_ok=True,parents=True)
    videos={r["id"]:extract(r,txt) for r in records()}
    link_shorts(videos)
    cards=make_cards(videos)
    build_index(out,videos,cards)
    archive=list(videos.values())
    archive.sort(key=lambda v:v["date"],reverse=True)
    saved=[v for v in archive if v["spans"]]
    refs=[r for c in cards for r in c["refs"]]
    kinds={}
    for kind in ("常规视频","Shorts","直播回放"):
        group=[v for v in archive if v["kind"]==kind]
        counts=Counter(v["status"] for v in group)
        kinds[kind]=dict(total=len(group),saved=counts["saved"],members=counts["members"],
                         other=len(group)-counts["saved"]-counts["members"])
    stats=dict(total=len(archive),saved=len(saved),counts=Counter(v["status"] for v in archive),
               kinds=kinds,paragraphs=sum(v["paragraphs"] for v in saved),characters=sum(v["characters"] for v in saved),
               cards=len(cards),refs=len(refs),sources=len({r["id"] for r in refs}),
               related=sum("related" in v for v in archive),
               intros=sum(bool(v["intro"]) and not v["spans"] for v in archive),
               hours=round(sum(v["duration"] or 0 for v in saved)/3600,1),
               first=min(v["date"] for v in saved if v["date"]),last=max(v["date"] for v in saved))
    reading=[dict(id=v["id"],date=v["date"],name=v["guide"],topic=v["topics"][0])
             for v in archive if v["guide"]]
    pack=dict(stats=stats,reading=reading,themes={k:dict(name=name,count=sum(k in v["topics"] for v in saved))
                                  for k,(name,_) in TOPICS.items()},cards=cards,status=STATUS)
    table=io.StringIO(newline="")
    writer=csv.writer(table)
    writer.writerow(["视频ID","类型","上传日期","标题","状态","语言","秒数","主题","人物线索","复核提示","段落","字符","字幕SHA256","链接","相关长片","导读"])
    for v in archive:
        writer.writerow([v["id"],v["kind"],v["date"],v["title"],STATUS[v["status"]],v["language"],v["duration"],
                         "、".join(TOPICS[k][0] for k in v["topics"]),"、".join(v["people"]),"、".join(v["flags"]),
                         v["paragraphs"],v["characters"],v["sha256"],link(v["id"],0),link(v["related"],0) if "related" in v else "",v["guide"]])
    (out/"catalog.csv").write_text(table.getvalue(),encoding="utf-8-sig",newline="")
    (digest/"research.json").write_text(json.dumps(pack,indent=1,ensure_ascii=False),encoding="utf-8")
    public_records=[{field:v[field] for field in ("id","kind","date","status","language","related") if field in v}
                    for v in archive]
    (digest/"catalog.json").write_text(json.dumps(public_records,ensure_ascii=False,indent=1),encoding="utf-8")
    (digest/"handbook.md").write_text(handbook(pack),encoding="utf-8")
    guide=["# 常规视频导读","",f"共 {len(reading)} 期。标题按研究问题重新概括，点击可回看原片。按主题归类，组内从早到晚排列。",""]
    for key,(name,_) in TOPICS.items():
        guide+=["## "+name,""]
        for v in reversed(archive):
            if v["guide"] and v["topics"][0]==key:
                guide.append(f"- {v['date']}　[{v['guide']}]({link(v['id'],0)})")
        guide.append("")
    (digest/"episodes.md").write_text("\n".join(guide),encoding="utf-8")
    template=(ROOT/"reader.html").read_text(encoding="utf-8")
    for path,entries in [(out/"index.html",archive),(digest/"Speculation-Lab.html",[])]:
        data=json.dumps(dict(**pack,videos=entries),separators=(",",":"),ensure_ascii=False).replace("<","\\u003c")
        path.write_text(template.replace("__LAB_DATA__",data),encoding="utf-8")
    print(json.dumps(stats,ensure_ascii=False))
    print([(t["name"],t["count"]) for t in pack["themes"].values()])


if __name__=="__main__":
    build()
