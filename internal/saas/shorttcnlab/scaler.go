package shorttcnlab

import "math"

func FitStandardScaler(rows []DatasetRow, featureSchemaHash string) Scaler {
	if len(rows) == 0 {
		return Scaler{Type: "standard", FeatureSchemaHash: featureSchemaHash}
	}
	featureCount := len(rows[0].Features)
	means := make([]float64, featureCount)
	stds := make([]float64, featureCount)
	for _, row := range rows {
		for j, v := range row.Features {
			means[j] += v
		}
	}
	for j := range means {
		means[j] /= float64(len(rows))
	}
	for _, row := range rows {
		for j, v := range row.Features {
			d := v - means[j]
			stds[j] += d * d
		}
	}
	for j := range stds {
		stds[j] = math.Sqrt(stds[j] / float64(len(rows)))
		if stds[j] < 1e-9 || math.IsNaN(stds[j]) || math.IsInf(stds[j], 0) {
			stds[j] = 1
		}
	}
	return Scaler{
		Type:              "standard",
		Means:             means,
		StdDevs:           stds,
		FitStart:          rows[0].OpenTime,
		FitEnd:            rows[len(rows)-1].OpenTime,
		FitSampleCount:    len(rows),
		FeatureSchemaHash: featureSchemaHash,
	}
}

func (s Scaler) Transform(features []float64) []float64 {
	out := make([]float64, len(features))
	for i, v := range features {
		mean := 0.0
		std := 1.0
		if i < len(s.Means) {
			mean = s.Means[i]
		}
		if i < len(s.StdDevs) && s.StdDevs[i] > 1e-9 {
			std = s.StdDevs[i]
		}
		out[i] = (v - mean) / std
	}
	return out
}
