package strategy

type Manifest struct {
	StrategyID  string `json:"strategy_id"`
	Name        string `json:"name"`
	Version     string `json:"version"`
	IsSpot      bool   `json:"is_spot"`
	Description string `json:"description"`
}
