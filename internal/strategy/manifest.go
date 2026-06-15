package strategy

type Manifest struct {
	StrategyID          string   `json:"strategy_id"`
	Name                string   `json:"name"`
	Version             string   `json:"version"`
	IsSpot              bool     `json:"is_spot"`
	Description         string   `json:"description"`
	Title               string   `json:"title,omitempty"`
	Color               string   `json:"color,omitempty"`
	Exchange            string   `json:"exchange,omitempty"`
	Pairs               []string `json:"pairs,omitempty"`
	DataIntervals       []string `json:"data_intervals,omitempty"`
	SupportedTimeframes []string `json:"supported_timeframes,omitempty"`
	ResearchOnly        bool     `json:"research_only,omitempty"`
	ShadowOnly          bool     `json:"shadow_only,omitempty"`
	ProductionEnabled   bool     `json:"production_enabled,omitempty"`
	PromoteAllowed      bool     `json:"promote_allowed,omitempty"`
	SupportsEvolution   bool     `json:"supports_evolution,omitempty"`
	StrategyConfigKey   string   `json:"config_key,omitempty"`
}

func NormalizeManifest(manifest Manifest) Manifest {
	if manifest.IsSpot && len(manifest.DataIntervals) == 0 {
		manifest.DataIntervals = []string{"1d"}
	}
	return manifest
}
