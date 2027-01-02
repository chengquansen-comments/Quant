package ms275e

import "quantsaas/internal/strategy"

const StrategyID = "ms275e"
const Version = "Z8.MS275E@0.1.0"

var Manifest = strategy.Manifest{
	StrategyID: StrategyID, Version: "0.1.0", Name: "MS275E 三仓组合", Title: "MS275E 三仓组合",
	Description:       "按纽约共同收盘及加密日切决定双核资金申请、第三仓归还和存量保护。仅支持完整组合输入下的只读复核及回测。禁止自动委托。",
	StrategyConfigKey: "ms275e", Exchange: "加密与美股组合研究", Color: "#136D67",
	Pairs: []string{"加密组合", "半导体组合", "第三仓"}, DataIntervals: []string{"1d"}, SupportedTimeframes: []string{"1d"},
	ResearchOnly: true, ShadowOnly: true,
}
