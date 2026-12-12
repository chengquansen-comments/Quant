# 独立离线复现

解压 `reproduce-rr2b.zip`，在解压根目录安装 `requirements-rr2b.txt` 并执行。

```text
python -m pip install -r requirements-rr2b.txt
python -m tools.market.all_weather_rr2b
```

复现包包含 DR-1 冻结账本及输入、原执行适配器、冻结 DR-4 现金替代 B 子账本、本轮预注册、代码和预期 SHA-256。运行后对照 `expected-rr2b.json` 的核心输出。Python 3.11。复现过程使用冻结归档行情。
