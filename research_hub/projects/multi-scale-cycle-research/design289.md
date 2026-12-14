# R289–291 · POLICY-WINDOW 1.0 · 政策窗口、信息与信用

使用旧金山联储 [USMPD](https://www.frbsf.org/research-and-insights/data-and-indicators/us-monetary-policy-event-study-database/) 的 [2026-12-10 档案](https://www.frbsf.org/wp-content/uploads/USMPD.xlsx?2026-12-11)，只做历史事件诊断。无发布版本链，严禁把事件时刻当作研究数据库可下载时刻。R289 先核对 Statements、Press Conferences、Monetary Events 三表的东部时间、计划外标记、可用性和窗口衔接。声明窗口从前 10 到后 20 分钟，记者会从前 10 到后 60 分钟。对不连续窗口不能将两个短段相加代替完整会议变化。按原文件单位将利率百分点变为基点，股票百分数独立保留。检查 MP1 当前目标利率和 MP2 下次目标的差异及零值，单独列 1994–2007、2008–2015、2016–2019、2020–26，主研究截止 2026-10-21。

R290 对同日存在记者会的定期会议，比较声明和记者会两个窗口的两年期美债变化，使用符号一致性、反向贡献和总窗校验。采用全窗 UST2Y 与标普现货回报的同向、反向、零三分法描述信息环境，受[货币政策与信息冲击研究](https://peterkaradi.github.io/website/WorkInProgress/JarocinskiKaradiMPFRNCBI.pdf)启发，不能把符号直接解释为结构冲击。只用真实事件，不能以预排日替代。

R291 只看声明前一 SOXX 会话已可知的信用与利率条件。用 R41 的 HY−IG 和 DGS2 严格首版和 21 个共同观察差、R186 冻结的 BAA−AAA 长档现值作为分开的事后参考。后者按两个会话滞后，不能宣称首版。只对定期声明，按前会话信用变化正负与全窗 UST2Y 变动正负列事件数，核对 DGS2 代理是否一致，保留零值、分早晚和极端事件影响。旧版与末版分表，不建成交易信号。
