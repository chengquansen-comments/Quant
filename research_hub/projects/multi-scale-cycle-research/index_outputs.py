"""Generate a repository-relative index for the checkpoint, including all scripts."""
from pathlib import Path
import json,re,subprocess
from collections import Counter
here=Path(__file__).resolve().parent
def load(name):
    return json.loads((here/name).read_bytes())
def index():
    paths=subprocess.check_output(["git","ls-files","-z","--","."],cwd=here).decode().strip("\0").split("\0")
    state=load("state.json")
    ledger=load("ledger.json")
    used=set()
    lines=["# 研究证据总索引","",
      "从固定提交打开本页，所有相对链接均定位到同一版。历史复核和真实前瞻分开记录。以下计数包括跨资产、跨年龄的相关记录，不能作为独立试验次数。","",
      "|记录类型|结论|项数|","|---|---|---:|"]
    for (stage,result),n in sorted(Counter((r["stage"],r["outcome"]) for r in ledger).items()):
        lines.append(f"|{stage}|{result}|{n}|")
    def link(name,label=""):
        used.add(name)
        return f"[{label or Path(name).name}]({name})"
    def items(heading,names):
        if names:
            lines.extend(["","## "+heading,""])
            for i in range(0,len(names),5):
                lines.extend([" · ".join(link(p) for p in names[i:i+5]),""])
    items("宏观研究与公布后的预测",["FOUR-CYCLES.md","ASOF-20261216.md","CYCLE-HORIZONS.md","POST-RELEASE.md","AUDIT1266.md","FIELD-GUIDE.md","cycle-terms-report.html","turn-dates-report.html","post-release-report.html","r1103/preview.json"])
    items("入口与恢复",["README.md","state.json","ledger.json","application.json","mechanisms.md","reconciliation.json"])
    items("历史信号与拒绝卡片",[p for p in paths if p.startswith("cards/")])
    lines.extend(["## 每轮协议和证据","","|轮次和结论入口|该轮登记文件与证据|","|---|---|"])
    for n,title in enumerate(state["completed"],1):
        k=f"r{n:02}"
        name=k+"/state.md"
        assert name in paths,name
        files=[p for p in paths if (p.startswith(k+"/") and p!=name) or p in [f"design{n:02}.md",f"freeze{n:02}.md"]]
        lines.append("|"+link(name,title)+"|"+(" · ".join(map(link,files)) or "见该轮记录")+"|")
    lines.extend(["","## 知识与反证",""])
    for p in paths:
        if p.startswith("knowledge/"):
            lines.append("- "+link(p,load(p)["claim"]))
    items("计算与独立复核脚本",[p for p in paths if p.endswith(".py")])
    items("基础协议与输入指纹",[p for p in paths if p not in used and p not in (".gitignore","INDEX.md")])
    assert all((here/p).is_file() for p in used)
    return "\n".join(lines).rstrip()+"\n"
if __name__=="__main__":
    (here/"INDEX.md").write_text(index(),encoding="utf8")
