package strategy

type Manifest struct {
	StrategyID        string   `json:"strategy_id"`
	Name              string   `json:"name"`
	Version           string   `json:"version"`
	IsSpot            bool     `json:"is_spot"`
	Description       string   `json:"description"`
	Title             string   `json:"title,omitempty"`
	Color             string   `json:"color,omitempty"`
	Exchange          string   `json:"exchange,omitempty"`
	Pairs             []string `json:"pairs,omitempty"`
	SupportsEvolution bool     `json:"supports_evolution,omitempty"`
	StrategyConfigKey string   `json:"config_key,omitempty"`
}
