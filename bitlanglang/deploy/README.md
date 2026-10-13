# Bit浪浪 C 模拟盘｜常驻主机部署（仅公共行情，无真实订单）

GitHub Actions 每5分钟 cron **可能延迟/丢失**，不应承诺连续5分钟及时执行。提供 Linux `systemd` timer 以便部署至网络允许访问 Binance Spot + Binance USDⓈ-M 公共行情的常驻主机。**部署尚需有权访问该主机的操作者执行；文件提交到GitHub不等于已经部署到主机。**

要求：Python 3.11+，外部出站 HTTPS 访问 `data-api.binance.vision` 和 `fapi.binance.com`，时钟同步、稳定磁盘、服务器按所在司法辖区合规访问。纯标准库，无交易所API Key，无真实下单模块。

```bash
# 示例，以root准备隔离的低权限非登录系统用户
sudo useradd --system --home /var/lib/bitlanglang-paper --shell /usr/sbin/nologin bitlanglang || true
sudo install -d -o bitlanglang -g bitlanglang -m 0700 /var/lib/bitlanglang-paper
# 将已有 Quant 仓库签出到 /opt/Quant，授权只读
sudo cp /opt/Quant/bitlanglang/deploy/bitlanglang-paper.service /etc/systemd/system/
sudo cp /opt/Quant/bitlanglang/deploy/bitlanglang-paper.timer /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now bitlanglang-paper.timer
systemctl list-timers bitlanglang-paper.timer
sudo journalctl -u bitlanglang-paper.service -n 100 --no-pager
```

**不要把GitHub 5分钟模拟盘与独立VPS模拟盘同时激活为一个账户**：两套账本各自独立，无自动合并；选择一个作为唯一状态权威。旧GitHub模拟状态位于分支 `bitlanglang-paper-state`，如迁移需事先停止其定时任务，核验哈希链并将 `state.json` 复制到主机的 `/var/lib/bitlanglang-paper/state.json`，且必须保留完整证据。

- 查询状态：`sudo -u bitlanglang /usr/bin/python3 /opt/Quant/bitlanglang/paper_runner.py --state-dir /var/lib/bitlanglang-paper --status`
- 立即熔断：`sudo -u bitlanglang /usr/bin/python3 /opt/Quant/bitlanglang/paper_runner.py --state-dir /var/lib/bitlanglang-paper --halt '手动停止原因'`
- 注意：HALTED不会自动恢复。必须手动核查市场数据、时间边界、原持仓状态和数据库后依照变更流程进行可追溯修复；**不要删除state.json重置盈利曲线**。
- 当观察日缺少上一完整日的全市场实际排名，程序不允许按旧榜单假开仓；如果缺少在仓期间历史Mark则永久HALT。Github Actions调度不保证时间准确，错过的下一根5分钟K线不模拟“事后开仓”，只用于既有持仓补算。
- P2日线榜单回测是UTC日K收盘-to-收盘，而非用户看到的实时24小时滚动榜，程序按这套可追溯口径全市场重建，且采用同一三硬门槛与买点函数。
- 这是一个只读公共行情+虚拟资金系统，订单簿/强平/撮合并非真实交易所执行，GitHub报告或 VPS 模拟盈亏都不能被当作真实盈利。
