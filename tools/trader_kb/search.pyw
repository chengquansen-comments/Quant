import tkinter as tk
from tkinter import ttk
import webbrowser
from kb import db, channels
import re

topics = {
    "趋势跟踪": "trend following",
    "仓位管理": "position sizing",
    "风险管理": "risk management",
    "突破": "breakout",
    "止损": "stop loss",
    "回撤": "drawdown",
    "比特币": "bitcoin",
    "半导体": "semiconductor",
    "波动率": "volatility",
    "相对强度": "relative strength",
    "流动性": "liquidity",
    "均线": "moving average",
    "做空": "short selling",
    "动量": "momentum",
    "交易心理": "trading psychology",
}


def results(q, name):
    if not q:
        return
    for term in dict.fromkeys([q, topics.get(q, q)]):
        zh = re.search("[一-鿿]", term)
        sql = "select channel,day,title,video,sec,body from passages join videos on id=video where "
        sql += "instr(body,?)" if zh else "passages match ?"
        args = [term if zh else '"' + term.replace('"', '""') + '"']
        if name in channels:
            sql += " and channel=?"
            args.append(name)
        elif zh:
            sql += " and channel='rhinofinance'"
        if not zh:
            sql += " order by rank"
        counts = {}
        for row in db.execute(sql, args):
            key = row[0]
            if counts.get(key, 0) >= 5:
                continue
            counts[key] = counts.get(key, 0) + 1
            yield row
            if name in channels and counts[key] >= 5:
                break


def show(event=None):
    q = term.get().strip()
    output.delete("1.0", "end")
    data = list(results(q, source.get()))
    status.set(
        f"已索引 {db.execute('select count(*) from videos').fetchone()[0]:,} 期    ·    命中展示 {len(data)} 段    ·    每频道最多 5 段    ·    点击蓝色标题播放"
    )
    for j, (c, d, t, i, s, b) in enumerate(data):
        key = "link" + str(j)
        output.insert("end", f"{c}    {d}    {s//60}:{s%60:02d}\n", "meta")
        output.insert("end", t + "\n", ("title", key))
        output.tag_bind(
            key,
            "<Button-1>",
            lambda e, url=f"https://youtu.be/{i}?t={s}": webbrowser.open(url),
        )
        output.insert("end", b + "\n\n")


if __name__ == "__main__":
    app = tk.Tk()
    app.title("交易字幕库   /   Trading KB")
    app.geometry("1000x740")
    top = ttk.Frame(app, padding=16)
    top.pack(fill="x")
    term = ttk.Combobox(top, values=list(topics), font=("Microsoft YaHei UI", 12))
    term.set("风险管理")
    term.pack(side="left", fill="x", expand=True)
    source = ttk.Combobox(top, state="readonly", values=["全部频道"] + channels, width=25)
    source.current(0)
    source.pack(side="left", padx=12)
    ttk.Button(top, text="检索", command=show).pack(side="left")
    status = tk.StringVar()
    ttk.Label(app, textvariable=status, padding=(16, 4)).pack(anchor="w")
    output = tk.Text(
        app,
        wrap="word",
        font=("Microsoft YaHei UI", 11),
        padx=20,
        pady=16,
        spacing2=4,
        relief="flat",
    )
    output.pack(fill="both", expand=True, padx=16, pady=10)
    output.tag_config(
        "title",
        foreground="#1558b0",
        spacing3=6,
        font=("Microsoft YaHei UI", 12, "bold"),
    )
    output.tag_config("meta", foreground="#147365")
    app.bind("<Return>", show)
    app.after(100, show)
    app.mainloop()
