package ms275e

// Core order: BTC, ETH, SOL, HYPE, SOXS, SOXL, SPY. All budgets are equity fractions.
type Core [7]float64
type Alt [3]float64
type Pair [2]float64
type State struct {
	Phase                                string
	Day                                  string
	Trend, Concede, Discount, Lock, Sold Alt
	Tilt, Boost, Used                    float64
	Recalled, Returned                   bool
}
type Event struct {
	Phase, Day, Previous string
	Market               *Market
	Recall               *Recall
	Release              *Release
	Grant                *Grant
	Protect              *Protect
}
type Market struct {
	Base, Demand, Hold, Profit Alt
	Valid, Prior               [3]bool
	Panel                      [3][4]float64
	Efficiency                 [3]Alt
	Centre                     float64
}
type Recall struct {
	Goal, Old           []float64
	Plan, Hold, Pending Core
}
type Release struct{ Passive, Gap float64 }
type Grant struct {
	Votes                        [3]float64
	Energy                       [3]Pair
	Baseline                     Pair
	Space, Reserve, Owed, Equity float64
	Common, Carry, Hold, Pending Core
	Net                          Alt
	Profit                       bool
	Credit                       []Pair
	Weak, Sync                   float64
	Shock                        Core
	Tiers                        [7][][3]float64
}
type Protect struct {
	Base, Want, Hold, Price, Peak, Pnl, Variance, LastFast Alt
	Efficiency                                             [3]Alt
	Repair                                                 [3]bool
}
type Result struct {
	Wood, Pre, Target         Alt
	Third                     []float64
	Detail                    [3]float64
	Back, Limit               float64
	Desired, Native, Enhanced Pair
	Offer                     [13]float64
	Feature                   [5]float64
	Protected                 Alt
}
