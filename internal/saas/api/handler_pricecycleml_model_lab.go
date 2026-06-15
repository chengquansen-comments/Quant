package api

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"net/http"
	"os"
	"path/filepath"
	"strings"
	"sync"

	"quantsaas/internal/saas/pricecyclemllab"
	"quantsaas/internal/saas/store"
	"quantsaas/internal/strategies/pricecycleml"

	"github.com/gin-gonic/gin"
)

const defaultPriceCycleMLModelLabOutputDir = "data/local/pricecycleml"

type PriceCycleMLModelLabHandler struct {
	db        *store.DB
	outputDir string
	mu        sync.Mutex
	running   bool
}

type priceCycleMLModelLabRequest struct {
	Symbol       string  `json:"symbol"`
	Interval     string  `json:"interval"`
	MinRows      int     `json:"min_rows"`
	WarmupBars   int     `json:"warmup_bars"`
	ShortBars    int     `json:"short_bars"`
	MediumBars   int     `json:"medium_bars"`
	LongBars     int     `json:"long_bars"`
	LabelMode    string  `json:"label_mode"`
	TrainRatio   float64 `json:"train_ratio"`
	Epochs       int     `json:"epochs"`
	LearningRate float64 `json:"learning_rate"`
	L2           float64 `json:"l2"`
}

type priceCycleMLModelLabResponse struct {
	Available      bool                                        `json:"available"`
	Running        bool                                        `json:"running"`
	StrategyID     string                                      `json:"strategy_id"`
	Symbol         string                                      `json:"symbol"`
	Interval       string                                      `json:"interval"`
	OutputDir      string                                      `json:"output_dir"`
	KLineCount     int64                                       `json:"kline_count"`
	DatasetRows    int                                         `json:"dataset_rows"`
	CreatedAt      string                                      `json:"created_at,omitempty"`
	TrainStartMS   int64                                       `json:"train_start_ms,omitempty"`
	TrainEndMS     int64                                       `json:"train_end_ms,omitempty"`
	Artifacts      map[string]string                           `json:"artifacts"`
	Models         map[string]priceCycleMLModelLabModelSummary `json:"models,omitempty"`
	LatestScores   *pricecyclemllab.InferenceOutput            `json:"latest_scores,omitempty"`
	ReplayReport   *pricecyclemllab.ReplayReport               `json:"replay_report,omitempty"`
	ResearchMatrix *pricecyclemllab.ResearchMatrixReport       `json:"research_matrix,omitempty"`
}

type priceCycleMLModelLabModelSummary struct {
	Family            string  `json:"family"`
	FeatureCount      int     `json:"feature_count"`
	TrainRows         int     `json:"train_rows"`
	ValidationRows    int     `json:"validation_rows"`
	MeanValidationMAE float64 `json:"mean_validation_mae"`
	Confidence        float64 `json:"confidence"`
}

func NewPriceCycleMLModelLabHandler(db *store.DB) *PriceCycleMLModelLabHandler {
	return &PriceCycleMLModelLabHandler{
		db:        db,
		outputDir: defaultPriceCycleMLModelLabOutputDir,
	}
}

func newPriceCycleMLModelLabHandlerWithOutputDir(db *store.DB, outputDir string) *PriceCycleMLModelLabHandler {
	handler := NewPriceCycleMLModelLabHandler(db)
	handler.outputDir = outputDir
	return handler
}

func (h *PriceCycleMLModelLabHandler) Status(c *gin.Context) {
	req := h.requestFromQuery(c)
	response, err := h.status(c.Request.Context(), req)
	if err != nil {
		c.JSON(http.StatusInternalServerError, gin.H{"error": err.Error()})
		return
	}
	c.JSON(http.StatusOK, response)
}

func (h *PriceCycleMLModelLabHandler) Train(c *gin.Context) {
	if !h.tryStart() {
		c.JSON(http.StatusConflict, gin.H{"error": "pricecycleml model lab is already running"})
		return
	}
	defer h.finish()

	var req priceCycleMLModelLabRequest
	if err := c.ShouldBindJSON(&req); err != nil {
		c.JSON(http.StatusBadRequest, gin.H{"error": fmt.Sprintf("invalid request body: %v", err)})
		return
	}
	req = normalizePriceCycleMLModelLabRequest(req)

	response, err := h.train(c.Request.Context(), req)
	if err != nil {
		status := http.StatusBadRequest
		if !errors.Is(err, errPriceCycleMLModelLabInsufficientKLines) {
			status = http.StatusInternalServerError
		}
		c.JSON(status, gin.H{"error": err.Error()})
		return
	}
	c.JSON(http.StatusOK, response)
}

func (h *PriceCycleMLModelLabHandler) tryStart() bool {
	h.mu.Lock()
	defer h.mu.Unlock()
	if h.running {
		return false
	}
	h.running = true
	return true
}

func (h *PriceCycleMLModelLabHandler) finish() {
	h.mu.Lock()
	h.running = false
	h.mu.Unlock()
}

func (h *PriceCycleMLModelLabHandler) isRunning() bool {
	h.mu.Lock()
	defer h.mu.Unlock()
	return h.running
}

func (h *PriceCycleMLModelLabHandler) status(ctx context.Context, req priceCycleMLModelLabRequest) (priceCycleMLModelLabResponse, error) {
	req = normalizePriceCycleMLModelLabRequest(req)
	count, err := h.countKLines(ctx, req.Symbol, req.Interval)
	if err != nil {
		return priceCycleMLModelLabResponse{}, err
	}

	response := h.emptyResponse(req, count)
	response.Running = h.isRunning()
	paths := h.artifactPaths()

	var bundle pricecyclemllab.ModelBundle
	if err := readJSONFile(paths.model, &bundle); err != nil {
		if errors.Is(err, os.ErrNotExist) {
			return response, nil
		}
		return priceCycleMLModelLabResponse{}, err
	}
	response.applyBundle(bundle)
	response.Available = true

	var scores pricecyclemllab.InferenceOutput
	if err := readJSONFile(paths.scores, &scores); err == nil {
		response.LatestScores = &scores
	} else if !errors.Is(err, os.ErrNotExist) {
		return priceCycleMLModelLabResponse{}, err
	}
	var replay pricecyclemllab.ReplayReport
	if err := readJSONFile(paths.replay, &replay); err == nil {
		response.ReplayReport = &replay
	} else if !errors.Is(err, os.ErrNotExist) {
		return priceCycleMLModelLabResponse{}, err
	}
	var researchMatrix pricecyclemllab.ResearchMatrixReport
	if err := readJSONFile(paths.researchMatrix, &researchMatrix); err == nil {
		response.ResearchMatrix = &researchMatrix
	} else if !errors.Is(err, os.ErrNotExist) {
		return priceCycleMLModelLabResponse{}, err
	}
	return response, nil
}

func (h *PriceCycleMLModelLabHandler) train(ctx context.Context, req priceCycleMLModelLabRequest) (priceCycleMLModelLabResponse, error) {
	rows, err := h.loadKLines(ctx, req.Symbol, req.Interval)
	if err != nil {
		return priceCycleMLModelLabResponse{}, err
	}
	if len(rows) < req.MinRows {
		return priceCycleMLModelLabResponse{}, fmt.Errorf("%w: got %d rows, need at least %d", errPriceCycleMLModelLabInsufficientKLines, len(rows), req.MinRows)
	}

	datasetCfg := pricecyclemllab.DatasetConfig{
		WarmupBars: req.WarmupBars,
		LabelMode:  req.LabelMode,
		Horizons: pricecyclemllab.LabelHorizons{
			ShortBars:  req.ShortBars,
			MediumBars: req.MediumBars,
			LongBars:   req.LongBars,
		},
	}
	trainerCfg := pricecyclemllab.TrainerConfig{
		TrainRatio:   req.TrainRatio,
		Epochs:       req.Epochs,
		LearningRate: req.LearningRate,
		L2:           req.L2,
	}

	dataset, err := pricecyclemllab.BuildDatasetFromKLines(req.Symbol, req.Interval, rows, pricecycleml.DefaultConfig(), datasetCfg)
	if err != nil {
		return priceCycleMLModelLabResponse{}, err
	}
	bundle, err := pricecyclemllab.TrainBundle(dataset, trainerCfg)
	if err != nil {
		return priceCycleMLModelLabResponse{}, err
	}
	points, err := pricecyclemllab.BuildFeaturePointsFromKLines(rows, pricecycleml.DefaultConfig(), datasetCfg)
	if err != nil {
		return priceCycleMLModelLabResponse{}, err
	}
	scores, err := pricecyclemllab.PredictLatest(bundle, points)
	if err != nil {
		return priceCycleMLModelLabResponse{}, err
	}
	scoreSeries, err := pricecyclemllab.PredictScoreSeries(bundle, points)
	if err != nil {
		return priceCycleMLModelLabResponse{}, err
	}
	replay, err := pricecyclemllab.BuildReplayReport(ctx, rows, dataset, bundle, scoreSeries, pricecycleml.DefaultParams())
	if err != nil {
		return priceCycleMLModelLabResponse{}, err
	}
	researchMatrix, err := pricecyclemllab.BuildResearchMatrix(ctx, req.Symbol, req.Interval, rows, pricecycleml.DefaultConfig(), pricecycleml.DefaultParams(), datasetCfg, trainerCfg)
	if err != nil {
		return priceCycleMLModelLabResponse{}, err
	}

	paths := h.artifactPaths()
	if err := os.MkdirAll(h.outputDir, 0755); err != nil {
		return priceCycleMLModelLabResponse{}, err
	}
	if err := writeJSONFile(paths.dataset, dataset); err != nil {
		return priceCycleMLModelLabResponse{}, err
	}
	if err := writeJSONFile(paths.model, bundle); err != nil {
		return priceCycleMLModelLabResponse{}, err
	}
	if err := writeJSONFile(paths.report, bundle.Models); err != nil {
		return priceCycleMLModelLabResponse{}, err
	}
	if err := writeJSONFile(paths.scores, scores); err != nil {
		return priceCycleMLModelLabResponse{}, err
	}
	if err := writeJSONFile(paths.scoreSeries, scoreSeries); err != nil {
		return priceCycleMLModelLabResponse{}, err
	}
	if err := writeJSONFile(paths.replay, replay); err != nil {
		return priceCycleMLModelLabResponse{}, err
	}
	if err := writeJSONFile(paths.researchMatrix, researchMatrix); err != nil {
		return priceCycleMLModelLabResponse{}, err
	}

	response := h.emptyResponse(req, int64(len(rows)))
	response.Available = true
	response.DatasetRows = len(dataset.Rows)
	response.LatestScores = &scores
	response.ReplayReport = &replay
	response.ResearchMatrix = &researchMatrix
	response.applyBundle(bundle)
	return response, nil
}

var errPriceCycleMLModelLabInsufficientKLines = errors.New("insufficient pricecycleml klines")

type priceCycleMLArtifactPaths struct {
	dataset        string
	model          string
	report         string
	scores         string
	scoreSeries    string
	replay         string
	researchMatrix string
}

func (h *PriceCycleMLModelLabHandler) artifactPaths() priceCycleMLArtifactPaths {
	return priceCycleMLArtifactPaths{
		dataset:        filepath.Join(h.outputDir, "dataset.json"),
		model:          filepath.Join(h.outputDir, "model_bundle.json"),
		report:         filepath.Join(h.outputDir, "training_report.json"),
		scores:         filepath.Join(h.outputDir, "latest_scores.json"),
		scoreSeries:    filepath.Join(h.outputDir, "score_series.json"),
		replay:         filepath.Join(h.outputDir, "replay_report.json"),
		researchMatrix: filepath.Join(h.outputDir, "research_matrix.json"),
	}
}

func (h *PriceCycleMLModelLabHandler) emptyResponse(req priceCycleMLModelLabRequest, klineCount int64) priceCycleMLModelLabResponse {
	paths := h.artifactPaths()
	return priceCycleMLModelLabResponse{
		StrategyID: pricecyclemllab.StrategyID,
		Symbol:     req.Symbol,
		Interval:   req.Interval,
		OutputDir:  filepath.ToSlash(h.outputDir),
		KLineCount: klineCount,
		Artifacts: map[string]string{
			"dataset":         filepath.ToSlash(paths.dataset),
			"model":           filepath.ToSlash(paths.model),
			"report":          filepath.ToSlash(paths.report),
			"scores":          filepath.ToSlash(paths.scores),
			"score_series":    filepath.ToSlash(paths.scoreSeries),
			"replay":          filepath.ToSlash(paths.replay),
			"research_matrix": filepath.ToSlash(paths.researchMatrix),
		},
	}
}

func (r *priceCycleMLModelLabResponse) applyBundle(bundle pricecyclemllab.ModelBundle) {
	r.StrategyID = bundle.StrategyID
	r.Symbol = bundle.Symbol
	r.Interval = bundle.Interval
	r.CreatedAt = bundle.CreatedAt
	r.TrainStartMS = bundle.TrainStartMS
	r.TrainEndMS = bundle.TrainEndMS
	r.Models = make(map[string]priceCycleMLModelLabModelSummary, len(bundle.Models))
	for key, model := range bundle.Models {
		r.Models[key] = priceCycleMLModelLabModelSummary{
			Family:            model.Family,
			FeatureCount:      len(model.FeatureNames),
			TrainRows:         model.TrainRows,
			ValidationRows:    model.ValidationRows,
			MeanValidationMAE: model.Metrics.MeanValidationMAE,
			Confidence:        model.Metrics.Confidence,
		}
		if r.DatasetRows == 0 {
			r.DatasetRows = model.TrainRows + model.ValidationRows
		}
	}
}

func (h *PriceCycleMLModelLabHandler) countKLines(ctx context.Context, symbol, interval string) (int64, error) {
	var count int64
	if err := h.db.WithContext(ctx).
		Model(&store.KLine{}).
		Where("symbol = ? AND interval = ?", symbol, interval).
		Count(&count).Error; err != nil {
		return 0, err
	}
	return count, nil
}

func (h *PriceCycleMLModelLabHandler) loadKLines(ctx context.Context, symbol, interval string) ([]store.KLine, error) {
	var rows []store.KLine
	if err := h.db.WithContext(ctx).
		Where("symbol = ? AND interval = ?", symbol, interval).
		Order("open_time ASC").
		Find(&rows).Error; err != nil {
		return nil, err
	}
	return rows, nil
}

func (h *PriceCycleMLModelLabHandler) requestFromQuery(c *gin.Context) priceCycleMLModelLabRequest {
	return normalizePriceCycleMLModelLabRequest(priceCycleMLModelLabRequest{
		Symbol:   c.DefaultQuery("symbol", "BTCUSDT"),
		Interval: c.DefaultQuery("interval", "1d"),
	})
}

func normalizePriceCycleMLModelLabRequest(req priceCycleMLModelLabRequest) priceCycleMLModelLabRequest {
	req.Symbol = strings.ToUpper(strings.TrimSpace(req.Symbol))
	if req.Symbol == "" {
		req.Symbol = "BTCUSDT"
	}
	req.Interval = strings.TrimSpace(req.Interval)
	if req.Interval == "" {
		req.Interval = "1d"
	}
	if req.MinRows <= 0 {
		req.MinRows = 800
	}
	if req.WarmupBars <= 0 {
		req.WarmupBars = pricecyclemllab.DefaultDatasetConfig().WarmupBars
	}
	defaultHorizons := pricecyclemllab.DefaultDatasetConfig().Horizons
	if req.ShortBars <= 0 {
		req.ShortBars = defaultHorizons.ShortBars
	}
	if req.MediumBars <= 0 {
		req.MediumBars = defaultHorizons.MediumBars
	}
	if req.LongBars <= 0 {
		req.LongBars = defaultHorizons.LongBars
	}
	req.LabelMode = strings.ToLower(strings.TrimSpace(req.LabelMode))
	if req.LabelMode == "" {
		req.LabelMode = pricecyclemllab.DefaultDatasetConfig().LabelMode
	}
	defaultTrainer := pricecyclemllab.DefaultTrainerConfig()
	if req.TrainRatio <= 0 || req.TrainRatio >= 1 {
		req.TrainRatio = defaultTrainer.TrainRatio
	}
	if req.Epochs <= 0 {
		req.Epochs = defaultTrainer.Epochs
	}
	if req.Epochs > 5000 {
		req.Epochs = 5000
	}
	if req.LearningRate <= 0 {
		req.LearningRate = defaultTrainer.LearningRate
	}
	if req.L2 < 0 {
		req.L2 = defaultTrainer.L2
	}
	return req
}

func readJSONFile(path string, value any) error {
	raw, err := os.ReadFile(path)
	if err != nil {
		return err
	}
	return json.Unmarshal(raw, value)
}

func writeJSONFile(path string, value any) error {
	raw, err := json.MarshalIndent(value, "", "  ")
	if err != nil {
		return err
	}
	return os.WriteFile(path, append(raw, '\n'), 0644)
}
