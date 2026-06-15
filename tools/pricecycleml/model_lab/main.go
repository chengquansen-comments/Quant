package main

import (
	"context"
	"encoding/json"
	"flag"
	"fmt"
	"os"
	"path/filepath"

	saasconfig "quantsaas/internal/saas/config"
	"quantsaas/internal/saas/pricecyclemllab"
	"quantsaas/internal/saas/store"
	"quantsaas/internal/strategies/pricecycleml"
)

type paths struct {
	dataset        string
	model          string
	report         string
	scores         string
	scoreSeries    string
	replay         string
	researchMatrix string
}

func main() {
	var (
		mode         = flag.String("mode", "all", "one of export, train, infer, all")
		configPath   = flag.String("config", "config.yaml", "path to SaaS/Lab config")
		symbol       = flag.String("symbol", "BTCUSDT", "spot trading pair")
		interval     = flag.String("interval", "1d", "local kline interval")
		outDir       = flag.String("out", filepath.Join("data", "pricecycleml"), "output directory")
		modelPath    = flag.String("model", "", "model bundle path for infer mode")
		minRows      = flag.Int("min-rows", 800, "minimum kline rows required")
		warmupBars   = flag.Int("warmup-bars", 370, "feature warmup bars")
		shortBars    = flag.Int("short-bars", 30, "short label horizon")
		mediumBars   = flag.Int("medium-bars", 90, "medium label horizon")
		longBars     = flag.Int("long-bars", 180, "long label horizon")
		labelMode    = flag.String("label-mode", pricecyclemllab.LabelModeTeacherBlend, "one of teacher_blend, future_outcomes")
		trainRatio   = flag.Float64("train-ratio", 0.80, "chronological train split ratio")
		epochs       = flag.Int("epochs", 320, "linear surrogate training epochs")
		learningRate = flag.Float64("learning-rate", 0.015, "gradient descent learning rate")
		l2           = flag.Float64("l2", 0.002, "L2 regularization")
	)
	flag.Parse()

	if err := run(context.Background(), *mode, *configPath, *symbol, *interval, *outDir, *modelPath, *minRows, datasetConfig(*warmupBars, *shortBars, *mediumBars, *longBars, *labelMode), trainerConfig(*trainRatio, *epochs, *learningRate, *l2)); err != nil {
		fmt.Fprintf(os.Stderr, "pricecycleml model lab: %v\n", err)
		os.Exit(1)
	}
}

func run(ctx context.Context, mode, configPath, symbol, interval, outDir, modelPath string, minRows int, datasetCfg pricecyclemllab.DatasetConfig, trainerCfg pricecyclemllab.TrainerConfig) error {
	if mode != "export" && mode != "train" && mode != "infer" && mode != "all" {
		return fmt.Errorf("unknown mode %q", mode)
	}
	if err := os.MkdirAll(outDir, 0755); err != nil {
		return err
	}
	outputs := outputPaths(outDir)
	if modelPath != "" {
		outputs.model = modelPath
	}

	rows, err := loadKLines(ctx, configPath, symbol, interval)
	if err != nil {
		return err
	}
	if len(rows) < minRows {
		return fmt.Errorf("only %d klines for %s %s; need at least %d", len(rows), symbol, interval, minRows)
	}

	strategyConfig := pricecycleml.DefaultConfig()
	var dataset pricecyclemllab.Dataset
	if mode == "export" || mode == "train" || mode == "all" {
		dataset, err = pricecyclemllab.BuildDatasetFromKLines(symbol, interval, rows, strategyConfig, datasetCfg)
		if err != nil {
			return err
		}
		if err := writeJSON(outputs.dataset, dataset); err != nil {
			return err
		}
		fmt.Printf("dataset=%s rows=%d\n", outputs.dataset, len(dataset.Rows))
	}

	var bundle pricecyclemllab.ModelBundle
	if mode == "train" || mode == "all" {
		bundle, err = pricecyclemllab.TrainBundle(dataset, trainerCfg)
		if err != nil {
			return err
		}
		if err := writeJSON(outputs.model, bundle); err != nil {
			return err
		}
		if err := writeJSON(outputs.report, bundle.Models); err != nil {
			return err
		}
		fmt.Printf("model=%s tcn_val_mae=%.4f patchtst_val_mae=%.4f\n",
			outputs.model,
			bundle.Models[pricecyclemllab.ModelKeyTCN].Metrics.MeanValidationMAE,
			bundle.Models[pricecyclemllab.ModelKeyPatchTST].Metrics.MeanValidationMAE,
		)
	}

	if mode == "infer" {
		if err := readJSON(outputs.model, &bundle); err != nil {
			return err
		}
	}
	if mode == "infer" || mode == "all" {
		points, err := pricecyclemllab.BuildFeaturePointsFromKLines(rows, strategyConfig, datasetCfg)
		if err != nil {
			return err
		}
		inference, err := pricecyclemllab.PredictLatest(bundle, points)
		if err != nil {
			return err
		}
		if err := writeJSON(outputs.scores, inference); err != nil {
			return err
		}
		scoreSeries, err := pricecyclemllab.PredictScoreSeries(bundle, points)
		if err != nil {
			return err
		}
		if err := writeJSON(outputs.scoreSeries, scoreSeries); err != nil {
			return err
		}
		if mode == "all" {
			replay, err := pricecyclemllab.BuildReplayReport(ctx, rows, dataset, bundle, scoreSeries, pricecycleml.DefaultParams())
			if err != nil {
				return err
			}
			if err := writeJSON(outputs.replay, replay); err != nil {
				return err
			}
			researchMatrix, err := pricecyclemllab.BuildResearchMatrix(ctx, symbol, interval, rows, strategyConfig, pricecycleml.DefaultParams(), datasetCfg, trainerCfg)
			if err != nil {
				return err
			}
			if err := writeJSON(outputs.researchMatrix, researchMatrix); err != nil {
				return err
			}
			fmt.Printf("replay=%s rule_roi=%.4f model_roi=%.4f roi_delta=%.4f\n",
				outputs.replay,
				replay.RuleOnly.ROI,
				replay.ModelReplay.ROI,
				replay.ROIDelta,
			)
			fmt.Printf("research_matrix=%s best=%s worst=%s verdict=%s\n",
				outputs.researchMatrix,
				researchMatrix.Summary.BestRun,
				researchMatrix.Summary.WorstRun,
				researchMatrix.Summary.Verdict,
			)
		}
		fmt.Printf("scores=%s open_time_ms=%d close=%.8f tcn_buy=%.2f patch_buy=%.2f\n",
			outputs.scores,
			inference.OpenTimeMS,
			inference.Close,
			inference.TCNScores.BuyScore,
			inference.PatchTSTScores.BuyScore,
		)
	}
	return nil
}

func loadKLines(ctx context.Context, configPath, symbol, interval string) ([]store.KLine, error) {
	if os.Getenv("JWT_SECRET") == "" {
		if err := os.Setenv("JWT_SECRET", "local-pricecycleml-model-lab-not-used"); err != nil {
			return nil, err
		}
	}
	cfg, err := saasconfig.Load(configPath)
	if err != nil {
		return nil, err
	}
	db, err := store.NewDB(cfg.Database)
	if err != nil {
		return nil, err
	}
	defer func() { _ = db.Close() }()

	var rows []store.KLine
	if err := db.WithContext(ctx).
		Where("symbol = ? AND interval = ?", symbol, interval).
		Order("open_time asc").
		Find(&rows).Error; err != nil {
		return nil, err
	}
	return rows, nil
}

func datasetConfig(warmup, short, medium, long int, labelMode string) pricecyclemllab.DatasetConfig {
	return pricecyclemllab.DatasetConfig{
		WarmupBars: warmup,
		LabelMode:  labelMode,
		Horizons: pricecyclemllab.LabelHorizons{
			ShortBars:  short,
			MediumBars: medium,
			LongBars:   long,
		},
	}
}

func trainerConfig(trainRatio float64, epochs int, learningRate, l2 float64) pricecyclemllab.TrainerConfig {
	return pricecyclemllab.TrainerConfig{
		TrainRatio:   trainRatio,
		Epochs:       epochs,
		LearningRate: learningRate,
		L2:           l2,
	}
}

func outputPaths(outDir string) paths {
	return paths{
		dataset:        filepath.Join(outDir, "dataset.json"),
		model:          filepath.Join(outDir, "model_bundle.json"),
		report:         filepath.Join(outDir, "training_report.json"),
		scores:         filepath.Join(outDir, "latest_scores.json"),
		scoreSeries:    filepath.Join(outDir, "score_series.json"),
		replay:         filepath.Join(outDir, "replay_report.json"),
		researchMatrix: filepath.Join(outDir, "research_matrix.json"),
	}
}

func writeJSON(path string, value interface{}) error {
	raw, err := json.MarshalIndent(value, "", "  ")
	if err != nil {
		return err
	}
	return os.WriteFile(path, append(raw, '\n'), 0644)
}

func readJSON(path string, value interface{}) error {
	raw, err := os.ReadFile(path)
	if err != nil {
		return err
	}
	return json.Unmarshal(raw, value)
}
