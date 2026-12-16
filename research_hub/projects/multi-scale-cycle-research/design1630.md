# EURO-HICP-RELEASE 1.0 · 通胀拐点会在第二次发布时消失吗

[Eurostat 说明](https://ec.europa.eu/eurostat/web/hicp/information-data)把同月的快速估计与其后完整报告分开。快报至完整报告的差不是一般历史修订。R1630 使用旧 [prc_hicp_fp](https://ec.europa.eu/eurostat/databrowser/view/prc_hicp_fp/default/table?lang=en) 与新 [prc_hicp_fpd](https://ec.europa.eu/eurostat/databrowser/view/prc_hicp_fpd/default/table?lang=en) 两份 JSON-stat，固定地理范围 EA，取同比 RCH_A。在 2025 年以前含当年使用当时旧档，2026 年起取新档。CP00 对 TOTAL；其余只比较标签和定义一致的能源、非能源工业品、服务、食品及分项、三个剔除项。正式主项总通胀、剔除能源食品酒烟的核心，分项不作十次独立重复。版本重叠逐值核对，不以事后新分类补旧值。

R1631 尝试以 [欧洲指标日历](https://ec.europa.eu/eurostat/news/euro-indicators/release-calendar)核对快报与完整月报日期。严格保留未知或计划日期，只有可靠实际公开日期才进入报价窗口。没有日期仍可做同期数值核查，不能赋予发布日预测地位。R1632 统计同月快报与随后完整报告的数值差、方向分歧及两种差距有多少是从零到非零。前一个月的完整值是共同基准，只做相邻月份。R1633 比较快报、完整报告各自相对前三个月的完整值变化，两次连续非零同向变化才确认，零保留相位并中断连续计数。并行检验两种早期口径，一种每次只把最新快报与上月已发布完整信息合并，另一种仅保留每月快报历史。若发布日不全仅为数值层面的条件实验。禁止使用当月两次数据当作两个连续月的确认。

R1634 分别衡量更早的快报提示能否在同月完整报告保留、下一月内补充确认、新增误报和遗漏。R1635 以方向一致期、下行和上行、年度集中及 2026 分类断点给出限制。首次发布和完整发布都需各自证据，未配对尾段不评。
