package api

import (
	"context"
	"crypto/sha256"
	"encoding/hex"
	"errors"
	"fmt"
	"net/http"
	"os"
	"path/filepath"
	"strings"
	"sync"

	"quantsaas/internal/saas/shorttcnlab"
	"quantsaas/internal/saas/store"

	"github.com/gin-gonic/gin"
)

const defaultShortTCNModelLabOutputRoot = "data/local/shorttcn"

type ShortTCNModelLabHandler struct {
	db         *store.DB
	outputRoot string
	mu         sync.Mutex
	running    bool
}

type shortTCNModelLabRequest struct {
	Symbol   string `json:"symbol"`
	Interval string `json:"interval"`
	MinRows  int    `json:"min_rows"`
}

type shortTCNModelLabResponse struct {
	Available                     bool                                     `json:"available"`
	Running                       bool                                     `json:"running"`
	StrategyID                    string                                   `json:"strategy_id"`
	Symbol                        string                                   `json:"symbol"`
	Interval                      string                                   `json:"interval"`
	OutputDir                     string                                   `json:"output_dir"`
	AvailableIntervals            []string                                 `json:"available_intervals"`
	ArtifactDirectories           map[string]string                        `json:"artifact_directories"`
	DiagnosticsAvailableIntervals []string                                 `json:"diagnostics_available_intervals"`
	DiagnosticsReportPaths        map[string]string                        `json:"diagnostics_report_paths"`
	DiagnosticsManifestHashes     map[string]string                        `json:"diagnostics_manifest_hashes"`
	LatestDiagnosticsGeneratedAt  string                                   `json:"latest_diagnostics_generated_at,omitempty"`
	LeakageWarningCount           int                                      `json:"leakage_warning_count"`
	ValidationAvailableIntervals  []string                                 `json:"validation_available_intervals"`
	ValidationReportPaths         map[string]string                        `json:"validation_report_paths"`
	ValidationManifestHashes      map[string]string                        `json:"validation_manifest_hashes"`
	LatestValidationGeneratedAt   string                                   `json:"latest_validation_generated_at,omitempty"`
	TemporalIntegrityWarningCount int                                      `json:"temporal_integrity_warning_count"`
	ValidationOnly                bool                                     `json:"validation_only"`
	FrozenBaselineHashes          map[string]string                        `json:"frozen_baseline_hashes"`
	OptionalMultisymbolStatus     string                                   `json:"optional_multisymbol_status,omitempty"`
	KLineCount                    int64                                    `json:"kline_count"`
	DatasetRows                   int                                      `json:"dataset_rows"`
	Config                        *shorttcnlab.Config                      `json:"config,omitempty"`
	Metadata                      *shorttcnlab.ModelMetadata               `json:"metadata,omitempty"`
	LatestScore                   *shorttcnlab.ScorePoint                  `json:"latest_score,omitempty"`
	ReplayReport                  *shorttcnlab.ReplayReport                `json:"replay_report,omitempty"`
	Baselines                     *shorttcnlab.BaselineReport              `json:"baselines,omitempty"`
	Controls                      *shorttcnlab.ControlsReport              `json:"controls,omitempty"`
	CostStress                    *shorttcnlab.CostStressReport            `json:"cost_stress,omitempty"`
	WFOReport                     *shorttcnlab.WFOReport                   `json:"wfo_report,omitempty"`
	Verdict                       *shorttcnlab.ResearchVerdict             `json:"verdict,omitempty"`
	ArtifactManifest              *shorttcnlab.ArtifactManifest            `json:"artifact_manifest,omitempty"`
	LatestManifestSummary         *shorttcnlab.ArtifactManifest            `json:"latest_manifest_summary,omitempty"`
	CompareReport                 *shorttcnlab.IntervalCompareReport       `json:"compare_report,omitempty"`
	Diagnostics                   *shorttcnlab.DiagnosticsReport           `json:"diagnostics,omitempty"`
	DiagnosticsCompare            *shorttcnlab.DiagnosticsCompareReport    `json:"diagnostics_compare,omitempty"`
	Validation                    *shorttcnlab.ValidationReport            `json:"validation,omitempty"`
	ValidationCompare             *shorttcnlab.ValidationCompareReport     `json:"validation_compare,omitempty"`
	Decomposition                 *shorttcnlab.AlphaDecompositionReport    `json:"alpha_decomposition,omitempty"`
	GoNoGo                        *shorttcnlab.ResearchGoNoGoReport        `json:"go_no_go,omitempty"`
	GoNoGoCompare                 *shorttcnlab.ResearchGoNoGoCompareReport `json:"go_no_go_compare,omitempty"`
	MultiSymbolValidation         *shorttcnlab.MultiSymbolValidationReport `json:"multisymbol_validation,omitempty"`
	ArtifactPaths                 map[string]string                        `json:"artifact_paths"`
	ResearchOnly                  bool                                     `json:"research_only"`
	ProductionEnabled             bool                                     `json:"production_enabled"`
	PromoteAllowed                bool                                     `json:"promote_allowed"`
	ShadowOnly                    bool                                     `json:"shadow_only"`
	IsDeepModel                   bool                                     `json:"is_deep_model"`
	PromotionBlockers             []string                                 `json:"promotion_blockers"`
}

func NewShortTCNModelLabHandler(db *store.DB) *ShortTCNModelLabHandler {
	return &ShortTCNModelLabHandler{db: db, outputRoot: defaultShortTCNModelLabOutputRoot}
}

func newShortTCNModelLabHandlerWithOutputRoot(db *store.DB, outputRoot string) *ShortTCNModelLabHandler {
	handler := NewShortTCNModelLabHandler(db)
	handler.outputRoot = outputRoot
	return handler
}

func (h *ShortTCNModelLabHandler) Status(c *gin.Context) {
	req := h.requestFromQuery(c)
	response, err := h.status(c.Request.Context(), req)
	if err != nil {
		c.JSON(http.StatusInternalServerError, gin.H{"error": err.Error()})
		return
	}
	c.JSON(http.StatusOK, response)
}

func (h *ShortTCNModelLabHandler) Report(c *gin.Context) {
	interval := strings.ToLower(strings.TrimSpace(c.DefaultQuery("interval", "4h")))
	view := strings.ToLower(strings.TrimSpace(c.DefaultQuery("view", "")))
	if interval == "compare" {
		if view == "diagnostics" {
			response, err := h.diagnosticsCompareStatus(c.DefaultQuery("symbol", "BTCUSDT"))
			if err != nil {
				if errors.Is(err, os.ErrNotExist) {
					c.JSON(http.StatusNotFound, gin.H{"error": fmt.Sprintf("shorttcn diagnostics compare report not found at %s", filepath.ToSlash(shorttcnlab.DiagnosticsCompareReportPath(h.outputRoot)))})
					return
				}
				c.JSON(http.StatusInternalServerError, gin.H{"error": err.Error()})
				return
			}
			c.JSON(http.StatusOK, response)
			return
		}
		if view == "validation" {
			response, err := h.validationCompareStatus(c.DefaultQuery("symbol", "BTCUSDT"))
			if err != nil {
				if errors.Is(err, os.ErrNotExist) {
					c.JSON(http.StatusNotFound, gin.H{"error": fmt.Sprintf("shorttcn validation compare report not found at %s", filepath.ToSlash(shorttcnlab.ValidationCompareReportPath(h.outputRoot)))})
					return
				}
				c.JSON(http.StatusInternalServerError, gin.H{"error": err.Error()})
				return
			}
			c.JSON(http.StatusOK, response)
			return
		}
		if view == "go-no-go" || view == "go_no_go" {
			response, err := h.goNoGoCompareStatus(c.DefaultQuery("symbol", "BTCUSDT"))
			if err != nil {
				if errors.Is(err, os.ErrNotExist) {
					c.JSON(http.StatusNotFound, gin.H{"error": fmt.Sprintf("shorttcn go/no-go compare report not found at %s", filepath.ToSlash(shorttcnlab.GoNoGoCompareReportPath(h.outputRoot)))})
					return
				}
				c.JSON(http.StatusInternalServerError, gin.H{"error": err.Error()})
				return
			}
			c.JSON(http.StatusOK, response)
			return
		}
		response, err := h.compareStatus(c.DefaultQuery("symbol", "BTCUSDT"))
		if err != nil {
			if errors.Is(err, os.ErrNotExist) {
				c.JSON(http.StatusNotFound, gin.H{"error": fmt.Sprintf("shorttcn compare report not found at %s", filepath.ToSlash(shorttcnlab.CompareReportPath(h.outputRoot)))})
				return
			}
			c.JSON(http.StatusInternalServerError, gin.H{"error": err.Error()})
			return
		}
		c.JSON(http.StatusOK, response)
		return
	}
	if interval == "multisymbol" || view == "multisymbol" {
		response, err := h.multiSymbolValidationStatus(c.DefaultQuery("symbol", "BTCUSDT"))
		if err != nil {
			if errors.Is(err, os.ErrNotExist) {
				c.JSON(http.StatusNotFound, gin.H{"error": fmt.Sprintf("shorttcn multisymbol validation report not found at %s", filepath.ToSlash(shorttcnlab.MultiSymbolValidationReportPath(filepath.Join(h.outputRoot, "multisymbol"))))})
				return
			}
			c.JSON(http.StatusInternalServerError, gin.H{"error": err.Error()})
			return
		}
		c.JSON(http.StatusOK, response)
		return
	}
	req := h.requestFromQuery(c)
	response, err := h.status(c.Request.Context(), req)
	if err != nil {
		c.JSON(http.StatusInternalServerError, gin.H{"error": err.Error()})
		return
	}
	if !response.Available {
		c.JSON(http.StatusNotFound, gin.H{
			"error":      fmt.Sprintf("shorttcn artifacts for interval %s not found under %s", req.Interval, response.OutputDir),
			"interval":   req.Interval,
			"output_dir": response.OutputDir,
		})
		return
	}
	if view == "diagnostics" {
		if err := h.loadDiagnostics(req.Interval, &response); err != nil {
			if errors.Is(err, os.ErrNotExist) {
				c.JSON(http.StatusNotFound, gin.H{
					"error":    fmt.Sprintf("shorttcn diagnostics artifact for interval %s not found", req.Interval),
					"interval": req.Interval,
					"path":     filepath.ToSlash(shorttcnlab.ArtifactPaths(h.outputDir(req.Interval))["diagnostics"]),
				})
				return
			}
			c.JSON(http.StatusInternalServerError, gin.H{"error": err.Error()})
			return
		}
	}
	if view == "validation" {
		if err := h.loadValidation(req.Interval, &response); err != nil {
			if errors.Is(err, os.ErrNotExist) {
				c.JSON(http.StatusNotFound, gin.H{
					"error":    fmt.Sprintf("shorttcn validation artifact for interval %s not found", req.Interval),
					"interval": req.Interval,
					"path":     filepath.ToSlash(shorttcnlab.ArtifactPaths(h.outputDir(req.Interval))["validation"]),
				})
				return
			}
			c.JSON(http.StatusInternalServerError, gin.H{"error": err.Error()})
			return
		}
	}
	if view == "decomposition" {
		if err := h.loadDecomposition(req.Interval, &response); err != nil {
			if errors.Is(err, os.ErrNotExist) {
				c.JSON(http.StatusNotFound, gin.H{
					"error":    fmt.Sprintf("shorttcn decomposition artifact for interval %s not found", req.Interval),
					"interval": req.Interval,
					"path":     filepath.ToSlash(shorttcnlab.ArtifactPaths(h.outputDir(req.Interval))["alpha_decomposition"]),
				})
				return
			}
			c.JSON(http.StatusInternalServerError, gin.H{"error": err.Error()})
			return
		}
	}
	if view == "go-no-go" || view == "go_no_go" {
		if err := h.loadGoNoGo(req.Interval, &response); err != nil {
			if errors.Is(err, os.ErrNotExist) {
				c.JSON(http.StatusNotFound, gin.H{
					"error":    fmt.Sprintf("shorttcn go/no-go artifact for interval %s not found", req.Interval),
					"interval": req.Interval,
					"path":     filepath.ToSlash(shorttcnlab.ArtifactPaths(h.outputDir(req.Interval))["go_no_go"]),
				})
				return
			}
			c.JSON(http.StatusInternalServerError, gin.H{"error": err.Error()})
			return
		}
	}
	c.JSON(http.StatusOK, response)
}

func (h *ShortTCNModelLabHandler) Train(c *gin.Context) {
	h.run(c)
}

func (h *ShortTCNModelLabHandler) Replay(c *gin.Context) {
	h.run(c)
}

func (h *ShortTCNModelLabHandler) WalkForward(c *gin.Context) {
	h.run(c)
}

func (h *ShortTCNModelLabHandler) run(c *gin.Context) {
	if !h.tryStart() {
		c.JSON(http.StatusConflict, gin.H{"error": "shorttcn model lab is already running"})
		return
	}
	defer h.finish()

	var req shortTCNModelLabRequest
	if err := c.ShouldBindJSON(&req); err != nil {
		c.JSON(http.StatusBadRequest, gin.H{"error": fmt.Sprintf("invalid request body: %v", err)})
		return
	}
	req = normalizeShortTCNModelLabRequest(req)
	response, err := h.runPipeline(c.Request.Context(), req)
	if err != nil {
		status := http.StatusInternalServerError
		if errors.Is(err, shorttcnlab.ErrInsufficientBars) {
			status = http.StatusBadRequest
		}
		c.JSON(status, gin.H{"error": err.Error()})
		return
	}
	c.JSON(http.StatusOK, response)
}

func (h *ShortTCNModelLabHandler) status(ctx context.Context, req shortTCNModelLabRequest) (shortTCNModelLabResponse, error) {
	req = normalizeShortTCNModelLabRequest(req)
	count, err := h.countKLines(ctx, req.Symbol, req.Interval)
	if err != nil {
		return shortTCNModelLabResponse{}, err
	}
	response := h.emptyResponse(req, count)
	response.Running = h.isRunning()
	response.AvailableIntervals = h.availableIntervals()
	response.ArtifactDirectories = h.artifactDirectories()
	if err := h.enrichDiagnosticsMetadata(&response); err != nil {
		return shortTCNModelLabResponse{}, err
	}
	if err := h.enrichValidationMetadata(&response); err != nil {
		return shortTCNModelLabResponse{}, err
	}
	paths := shorttcnlab.ArtifactPaths(h.outputDir(req.Interval))
	var manifest shorttcnlab.ArtifactManifest
	if err := shorttcnlab.ReadJSON(paths["manifest"], &manifest); err == nil {
		response.ArtifactManifest = &manifest
		response.LatestManifestSummary = &manifest
		response.PromotionBlockers = manifest.PromotionBlockers
		response.Available = true
	} else if !errors.Is(err, os.ErrNotExist) {
		return shortTCNModelLabResponse{}, err
	}
	var cfg shorttcnlab.Config
	if err := shorttcnlab.ReadJSON(paths["config_snapshot"], &cfg); err == nil {
		response.Config = &cfg
	} else if !errors.Is(err, os.ErrNotExist) {
		return shortTCNModelLabResponse{}, err
	}
	var bundle shorttcnlab.ModelBundle
	if err := shorttcnlab.ReadJSON(paths["model_bundle"], &bundle); err == nil {
		response.Metadata = &bundle.Metadata
		response.DatasetRows = bundle.Metrics.TrainRows + bundle.Metrics.ValidationRows
		response.Available = true
	} else if !errors.Is(err, os.ErrNotExist) {
		return shortTCNModelLabResponse{}, err
	}
	var scores []shorttcnlab.ScorePoint
	if err := shorttcnlab.ReadJSON(paths["score_series"], &scores); err == nil {
		response.LatestScore = shorttcnlab.LatestScore(scores)
		response.Available = true
	} else if !errors.Is(err, os.ErrNotExist) {
		return shortTCNModelLabResponse{}, err
	}
	var replay shorttcnlab.ReplayReport
	if err := shorttcnlab.ReadJSON(paths["replay"], &replay); err == nil {
		response.ReplayReport = &replay
		response.Available = true
	} else if !errors.Is(err, os.ErrNotExist) {
		return shortTCNModelLabResponse{}, err
	}
	var baselines shorttcnlab.BaselineReport
	if err := shorttcnlab.ReadJSON(paths["baselines"], &baselines); err == nil {
		response.Baselines = &baselines
	} else if !errors.Is(err, os.ErrNotExist) {
		return shortTCNModelLabResponse{}, err
	}
	var controls shorttcnlab.ControlsReport
	if err := shorttcnlab.ReadJSON(paths["controls"], &controls); err == nil {
		response.Controls = &controls
	} else if !errors.Is(err, os.ErrNotExist) {
		return shortTCNModelLabResponse{}, err
	}
	var costStress shorttcnlab.CostStressReport
	if err := shorttcnlab.ReadJSON(paths["cost_stress"], &costStress); err == nil {
		response.CostStress = &costStress
	} else if !errors.Is(err, os.ErrNotExist) {
		return shortTCNModelLabResponse{}, err
	}
	var wfo shorttcnlab.WFOReport
	if err := shorttcnlab.ReadJSON(paths["wfo"], &wfo); err == nil {
		response.WFOReport = &wfo
	} else if !errors.Is(err, os.ErrNotExist) {
		return shortTCNModelLabResponse{}, err
	}
	var verdict shorttcnlab.ResearchVerdict
	if err := shorttcnlab.ReadJSON(paths["verdict"], &verdict); err == nil {
		response.Verdict = &verdict
		response.PromotionBlockers = verdict.PromotionBlockers
	} else if !errors.Is(err, os.ErrNotExist) {
		return shortTCNModelLabResponse{}, err
	}
	return response, nil
}

func (h *ShortTCNModelLabHandler) runPipeline(ctx context.Context, req shortTCNModelLabRequest) (shortTCNModelLabResponse, error) {
	rows, err := h.loadKLines(ctx, req.Symbol, req.Interval)
	if err != nil {
		return shortTCNModelLabResponse{}, err
	}
	if len(rows) < req.MinRows {
		return shortTCNModelLabResponse{}, fmt.Errorf("%w: got %d rows, need at least %d", shorttcnlab.ErrInsufficientBars, len(rows), req.MinRows)
	}
	bars := priceBarsFromKLines(rows)
	cfg := shorttcnlab.DefaultConfig(req.Interval)
	cfg.Symbol = req.Symbol
	result, err := shorttcnlab.RunPipeline(req.Symbol, req.Interval, bars, cfg)
	if err != nil {
		return shortTCNModelLabResponse{}, err
	}
	artifactPaths, err := shorttcnlab.WriteArtifacts(h.outputDir(req.Interval), result)
	if err != nil {
		return shortTCNModelLabResponse{}, err
	}
	var manifest shorttcnlab.ArtifactManifest
	if err := shorttcnlab.ReadJSON(artifactPaths["manifest"], &manifest); err != nil {
		return shortTCNModelLabResponse{}, err
	}
	compare, err := shorttcnlab.WriteIntervalCompareReport(h.outputRoot, req.Symbol, []string{"1h", "4h"})
	if err != nil {
		return shortTCNModelLabResponse{}, err
	}
	diagnosticsCompare, err := shorttcnlab.WriteDiagnosticsCompareReport(h.outputRoot, req.Symbol, []string{"1h", "4h"})
	if err != nil {
		return shortTCNModelLabResponse{}, err
	}
	validationCompare, err := shorttcnlab.WriteValidationCompareReport(h.outputRoot, req.Symbol, []string{"1h", "4h"})
	if err != nil {
		return shortTCNModelLabResponse{}, err
	}
	goNoGoCompare, err := shorttcnlab.WriteGoNoGoCompareReport(h.outputRoot, req.Symbol, []string{"1h", "4h"})
	if err != nil {
		return shortTCNModelLabResponse{}, err
	}
	result.Artifacts = artifactPaths
	response := h.emptyResponse(req, int64(len(rows)))
	response.Available = true
	response.AvailableIntervals = h.availableIntervals()
	response.ArtifactDirectories = h.artifactDirectories()
	if err := h.enrichDiagnosticsMetadata(&response); err != nil {
		return shortTCNModelLabResponse{}, err
	}
	if err := h.enrichValidationMetadata(&response); err != nil {
		return shortTCNModelLabResponse{}, err
	}
	response.DatasetRows = len(result.Dataset.Rows)
	response.Config = &result.Config
	response.Metadata = &result.Metadata
	response.LatestScore = shorttcnlab.LatestScore(result.ScoreSeries)
	response.ReplayReport = &result.ReplayReport
	response.Baselines = &result.Baselines
	response.Controls = &result.Controls
	response.CostStress = &result.CostStress
	response.WFOReport = &result.WFOReport
	response.Verdict = &result.Verdict
	response.ArtifactManifest = &manifest
	response.LatestManifestSummary = &manifest
	response.CompareReport = &compare
	response.Diagnostics = &result.Diagnostics
	response.DiagnosticsCompare = &diagnosticsCompare
	response.Validation = &result.Validation
	response.ValidationCompare = &validationCompare
	response.Decomposition = &result.Decomposition
	response.GoNoGo = &result.GoNoGo
	response.GoNoGoCompare = &goNoGoCompare
	response.ArtifactPaths = artifactPaths
	response.PromotionBlockers = result.Verdict.PromotionBlockers
	return response, nil
}

func (h *ShortTCNModelLabHandler) emptyResponse(req shortTCNModelLabRequest, klineCount int64) shortTCNModelLabResponse {
	outDir := h.outputDir(req.Interval)
	paths := shorttcnlab.ArtifactPaths(outDir)
	artifactPaths := make(map[string]string, len(paths))
	for key, value := range paths {
		artifactPaths[key] = filepath.ToSlash(value)
	}
	return shortTCNModelLabResponse{
		StrategyID:        shorttcnlab.StrategyID,
		Symbol:            req.Symbol,
		Interval:          req.Interval,
		OutputDir:         filepath.ToSlash(outDir),
		KLineCount:        klineCount,
		ArtifactPaths:     artifactPaths,
		ResearchOnly:      true,
		ProductionEnabled: false,
		PromoteAllowed:    false,
		ShadowOnly:        true,
		IsDeepModel:       false,
		ValidationOnly:    true,
		PromotionBlockers: shorttcnlab.BasePromotionBlockers(),
	}
}

func (h *ShortTCNModelLabHandler) compareStatus(symbol string) (shortTCNModelLabResponse, error) {
	symbol = strings.ToUpper(strings.TrimSpace(symbol))
	if symbol == "" {
		symbol = "BTCUSDT"
	}
	var compare shorttcnlab.IntervalCompareReport
	if err := shorttcnlab.ReadJSON(shorttcnlab.CompareReportPath(h.outputRoot), &compare); err != nil {
		return shortTCNModelLabResponse{}, err
	}
	response := h.emptyResponse(shortTCNModelLabRequest{Symbol: symbol, Interval: "compare"}, 0)
	response.Available = true
	response.OutputDir = filepath.ToSlash(h.outputRoot)
	response.AvailableIntervals = h.availableIntervals()
	response.ArtifactDirectories = h.artifactDirectories()
	if err := h.enrichDiagnosticsMetadata(&response); err != nil {
		return shortTCNModelLabResponse{}, err
	}
	if err := h.enrichValidationMetadata(&response); err != nil {
		return shortTCNModelLabResponse{}, err
	}
	response.ArtifactPaths = map[string]string{"compare": filepath.ToSlash(shorttcnlab.CompareReportPath(h.outputRoot))}
	response.CompareReport = &compare
	response.PromotionBlockers = compare.PromotionBlockers
	return response, nil
}

func (h *ShortTCNModelLabHandler) diagnosticsCompareStatus(symbol string) (shortTCNModelLabResponse, error) {
	symbol = strings.ToUpper(strings.TrimSpace(symbol))
	if symbol == "" {
		symbol = "BTCUSDT"
	}
	var compare shorttcnlab.DiagnosticsCompareReport
	if err := shorttcnlab.ReadJSON(shorttcnlab.DiagnosticsCompareReportPath(h.outputRoot), &compare); err != nil {
		return shortTCNModelLabResponse{}, err
	}
	response := h.emptyResponse(shortTCNModelLabRequest{Symbol: symbol, Interval: "compare"}, 0)
	response.Available = true
	response.OutputDir = filepath.ToSlash(h.outputRoot)
	response.AvailableIntervals = h.availableIntervals()
	response.ArtifactDirectories = h.artifactDirectories()
	if err := h.enrichDiagnosticsMetadata(&response); err != nil {
		return shortTCNModelLabResponse{}, err
	}
	if err := h.enrichValidationMetadata(&response); err != nil {
		return shortTCNModelLabResponse{}, err
	}
	response.ArtifactPaths = map[string]string{"diagnostics_compare": filepath.ToSlash(shorttcnlab.DiagnosticsCompareReportPath(h.outputRoot))}
	response.DiagnosticsCompare = &compare
	response.PromotionBlockers = compare.PromotionBlockers
	return response, nil
}

func (h *ShortTCNModelLabHandler) validationCompareStatus(symbol string) (shortTCNModelLabResponse, error) {
	symbol = strings.ToUpper(strings.TrimSpace(symbol))
	if symbol == "" {
		symbol = "BTCUSDT"
	}
	var compare shorttcnlab.ValidationCompareReport
	if err := shorttcnlab.ReadJSON(shorttcnlab.ValidationCompareReportPath(h.outputRoot), &compare); err != nil {
		return shortTCNModelLabResponse{}, err
	}
	response := h.emptyResponse(shortTCNModelLabRequest{Symbol: symbol, Interval: "compare"}, 0)
	response.Available = true
	response.OutputDir = filepath.ToSlash(h.outputRoot)
	response.AvailableIntervals = h.availableIntervals()
	response.ArtifactDirectories = h.artifactDirectories()
	if err := h.enrichDiagnosticsMetadata(&response); err != nil {
		return shortTCNModelLabResponse{}, err
	}
	if err := h.enrichValidationMetadata(&response); err != nil {
		return shortTCNModelLabResponse{}, err
	}
	response.ArtifactPaths = map[string]string{"validation_compare": filepath.ToSlash(shorttcnlab.ValidationCompareReportPath(h.outputRoot))}
	response.ValidationCompare = &compare
	response.PromotionBlockers = compare.PromotionBlockers
	return response, nil
}

func (h *ShortTCNModelLabHandler) goNoGoCompareStatus(symbol string) (shortTCNModelLabResponse, error) {
	symbol = strings.ToUpper(strings.TrimSpace(symbol))
	if symbol == "" {
		symbol = "BTCUSDT"
	}
	var compare shorttcnlab.ResearchGoNoGoCompareReport
	if err := shorttcnlab.ReadJSON(shorttcnlab.GoNoGoCompareReportPath(h.outputRoot), &compare); err != nil {
		return shortTCNModelLabResponse{}, err
	}
	response := h.emptyResponse(shortTCNModelLabRequest{Symbol: symbol, Interval: "compare"}, 0)
	response.Available = true
	response.OutputDir = filepath.ToSlash(h.outputRoot)
	response.AvailableIntervals = h.availableIntervals()
	response.ArtifactDirectories = h.artifactDirectories()
	if err := h.enrichDiagnosticsMetadata(&response); err != nil {
		return shortTCNModelLabResponse{}, err
	}
	if err := h.enrichValidationMetadata(&response); err != nil {
		return shortTCNModelLabResponse{}, err
	}
	response.ArtifactPaths = map[string]string{"go_no_go_compare": filepath.ToSlash(shorttcnlab.GoNoGoCompareReportPath(h.outputRoot))}
	response.GoNoGoCompare = &compare
	response.PromotionBlockers = compare.PromotionBlockers
	return response, nil
}

func (h *ShortTCNModelLabHandler) multiSymbolValidationStatus(symbol string) (shortTCNModelLabResponse, error) {
	symbol = strings.ToUpper(strings.TrimSpace(symbol))
	if symbol == "" {
		symbol = "BTCUSDT"
	}
	outDir := filepath.Join(h.outputRoot, "multisymbol")
	var report shorttcnlab.MultiSymbolValidationReport
	if err := shorttcnlab.ReadJSON(shorttcnlab.MultiSymbolValidationReportPath(outDir), &report); err != nil {
		return shortTCNModelLabResponse{}, err
	}
	response := h.emptyResponse(shortTCNModelLabRequest{Symbol: symbol, Interval: "multisymbol"}, 0)
	response.Available = true
	response.OutputDir = filepath.ToSlash(outDir)
	response.AvailableIntervals = h.availableIntervals()
	response.ArtifactDirectories = h.artifactDirectories()
	if err := h.enrichDiagnosticsMetadata(&response); err != nil {
		return shortTCNModelLabResponse{}, err
	}
	if err := h.enrichValidationMetadata(&response); err != nil {
		return shortTCNModelLabResponse{}, err
	}
	response.ArtifactPaths = map[string]string{"multisymbol_validation": filepath.ToSlash(shorttcnlab.MultiSymbolValidationReportPath(outDir))}
	response.MultiSymbolValidation = &report
	response.OptionalMultisymbolStatus = report.Status
	response.PromotionBlockers = report.Blockers
	return response, nil
}

func (h *ShortTCNModelLabHandler) loadDiagnostics(interval string, response *shortTCNModelLabResponse) error {
	paths := shorttcnlab.ArtifactPaths(h.outputDir(interval))
	var diagnostics shorttcnlab.DiagnosticsReport
	if err := shorttcnlab.ReadJSON(paths["diagnostics"], &diagnostics); err != nil {
		return err
	}
	response.Diagnostics = &diagnostics
	response.PromotionBlockers = diagnostics.DiagnosticBlockers
	response.LatestDiagnosticsGeneratedAt = diagnostics.GeneratedAt
	response.LeakageWarningCount = len(diagnostics.LeakageChecks.Warnings)
	return nil
}

func (h *ShortTCNModelLabHandler) loadValidation(interval string, response *shortTCNModelLabResponse) error {
	paths := shorttcnlab.ArtifactPaths(h.outputDir(interval))
	var validation shorttcnlab.ValidationReport
	if err := shorttcnlab.ReadJSON(paths["validation"], &validation); err != nil {
		return err
	}
	response.Validation = &validation
	response.PromotionBlockers = validation.ValidationBlockers
	response.LatestValidationGeneratedAt = validation.GeneratedAt
	response.TemporalIntegrityWarningCount = len(validation.TemporalIntegrity.Warnings)
	response.ValidationOnly = validation.ValidationOnly
	return nil
}

func (h *ShortTCNModelLabHandler) loadDecomposition(interval string, response *shortTCNModelLabResponse) error {
	paths := shorttcnlab.ArtifactPaths(h.outputDir(interval))
	var report shorttcnlab.AlphaDecompositionReport
	if err := shorttcnlab.ReadJSON(paths["alpha_decomposition"], &report); err != nil {
		return err
	}
	response.Decomposition = &report
	response.PromotionBlockers = report.PromotionBlockers
	return nil
}

func (h *ShortTCNModelLabHandler) loadGoNoGo(interval string, response *shortTCNModelLabResponse) error {
	paths := shorttcnlab.ArtifactPaths(h.outputDir(interval))
	var report shorttcnlab.ResearchGoNoGoReport
	if err := shorttcnlab.ReadJSON(paths["go_no_go"], &report); err != nil {
		return err
	}
	response.GoNoGo = &report
	response.PromotionBlockers = report.PromotionBlockers
	return nil
}

func (h *ShortTCNModelLabHandler) enrichDiagnosticsMetadata(response *shortTCNModelLabResponse) error {
	response.DiagnosticsAvailableIntervals = make([]string, 0, 2)
	response.DiagnosticsReportPaths = map[string]string{
		"1h":      filepath.ToSlash(shorttcnlab.ArtifactPaths(h.outputDir("1h"))["diagnostics"]),
		"4h":      filepath.ToSlash(shorttcnlab.ArtifactPaths(h.outputDir("4h"))["diagnostics"]),
		"compare": filepath.ToSlash(shorttcnlab.DiagnosticsCompareReportPath(h.outputRoot)),
	}
	response.DiagnosticsManifestHashes = make(map[string]string)
	latest := ""
	warnings := 0
	for _, interval := range []string{"1h", "4h"} {
		paths := shorttcnlab.ArtifactPaths(h.outputDir(interval))
		var diagnostics shorttcnlab.DiagnosticsReport
		if err := shorttcnlab.ReadJSON(paths["diagnostics"], &diagnostics); err != nil {
			if errors.Is(err, os.ErrNotExist) {
				continue
			}
			return err
		}
		response.DiagnosticsAvailableIntervals = append(response.DiagnosticsAvailableIntervals, interval)
		warnings += len(diagnostics.LeakageChecks.Warnings)
		if diagnostics.GeneratedAt > latest {
			latest = diagnostics.GeneratedAt
		}
		var manifest shorttcnlab.ArtifactManifest
		if err := shorttcnlab.ReadJSON(paths["manifest"], &manifest); err != nil {
			if errors.Is(err, os.ErrNotExist) {
				continue
			}
			return err
		}
		for _, artifact := range manifest.Artifacts {
			if artifact.Name == "short_diagnostics_report.json" {
				response.DiagnosticsManifestHashes[interval] = artifact.SHA256
				break
			}
		}
	}
	if _, err := os.Stat(shorttcnlab.DiagnosticsCompareReportPath(h.outputRoot)); err == nil {
		response.DiagnosticsAvailableIntervals = append(response.DiagnosticsAvailableIntervals, "compare")
	} else if err != nil && !errors.Is(err, os.ErrNotExist) {
		return err
	}
	response.LatestDiagnosticsGeneratedAt = latest
	response.LeakageWarningCount = warnings
	return nil
}

func (h *ShortTCNModelLabHandler) enrichValidationMetadata(response *shortTCNModelLabResponse) error {
	response.ValidationAvailableIntervals = make([]string, 0, 3)
	response.ValidationReportPaths = map[string]string{
		"1h":          filepath.ToSlash(shorttcnlab.ArtifactPaths(h.outputDir("1h"))["validation"]),
		"4h":          filepath.ToSlash(shorttcnlab.ArtifactPaths(h.outputDir("4h"))["validation"]),
		"compare":     filepath.ToSlash(shorttcnlab.ValidationCompareReportPath(h.outputRoot)),
		"multisymbol": filepath.ToSlash(shorttcnlab.MultiSymbolValidationReportPath(filepath.Join(h.outputRoot, "multisymbol"))),
	}
	response.ValidationManifestHashes = make(map[string]string)
	response.FrozenBaselineHashes = make(map[string]string)
	latest := ""
	warnings := 0
	for _, interval := range []string{"1h", "4h"} {
		paths := shorttcnlab.ArtifactPaths(h.outputDir(interval))
		var validation shorttcnlab.ValidationReport
		if err := shorttcnlab.ReadJSON(paths["validation"], &validation); err != nil {
			if errors.Is(err, os.ErrNotExist) {
				continue
			}
			return err
		}
		response.ValidationAvailableIntervals = append(response.ValidationAvailableIntervals, interval)
		warnings += len(validation.TemporalIntegrity.Warnings)
		response.FrozenBaselineHashes[interval] = validation.FrozenBaseline.ModelSnapshotSHA256
		if validation.GeneratedAt > latest {
			latest = validation.GeneratedAt
		}
		var manifest shorttcnlab.ArtifactManifest
		if err := shorttcnlab.ReadJSON(paths["manifest"], &manifest); err != nil {
			if errors.Is(err, os.ErrNotExist) {
				continue
			}
			return err
		}
		for _, artifact := range manifest.Artifacts {
			if artifact.Name == "short_validation_report.json" {
				response.ValidationManifestHashes[interval] = artifact.SHA256
				break
			}
		}
	}
	if _, err := os.Stat(shorttcnlab.ValidationCompareReportPath(h.outputRoot)); err == nil {
		response.ValidationAvailableIntervals = append(response.ValidationAvailableIntervals, "compare")
		if hash, hashErr := shorttcnlabHashFile(shorttcnlab.ValidationCompareReportPath(h.outputRoot)); hashErr == nil {
			response.ValidationManifestHashes["compare"] = hash
		}
	} else if err != nil && !errors.Is(err, os.ErrNotExist) {
		return err
	}
	multiPath := shorttcnlab.MultiSymbolValidationReportPath(filepath.Join(h.outputRoot, "multisymbol"))
	if _, err := os.Stat(multiPath); err == nil {
		response.ValidationAvailableIntervals = append(response.ValidationAvailableIntervals, "multisymbol")
		var report shorttcnlab.MultiSymbolValidationReport
		if err := shorttcnlab.ReadJSON(multiPath, &report); err == nil {
			response.OptionalMultisymbolStatus = report.Status
		}
		if hash, hashErr := shorttcnlabHashFile(multiPath); hashErr == nil {
			response.ValidationManifestHashes["multisymbol"] = hash
		}
	} else if err != nil && !errors.Is(err, os.ErrNotExist) {
		return err
	}
	response.LatestValidationGeneratedAt = latest
	response.TemporalIntegrityWarningCount = warnings
	response.ValidationOnly = true
	return nil
}

func (h *ShortTCNModelLabHandler) availableIntervals() []string {
	out := make([]string, 0, 2)
	for _, interval := range []string{"1h", "4h"} {
		paths := shorttcnlab.ArtifactPaths(h.outputDir(interval))
		if _, err := os.Stat(paths["manifest"]); err == nil {
			out = append(out, interval)
			continue
		}
		if _, err := os.Stat(paths["replay"]); err == nil {
			out = append(out, interval)
		}
	}
	return out
}

func (h *ShortTCNModelLabHandler) artifactDirectories() map[string]string {
	return map[string]string{
		"1h":      filepath.ToSlash(h.outputDir("1h")),
		"4h":      filepath.ToSlash(h.outputDir("4h")),
		"compare": filepath.ToSlash(h.outputRoot),
	}
}

func shorttcnlabHashFile(path string) (string, error) {
	raw, err := os.ReadFile(path)
	if err != nil {
		return "", err
	}
	sum := sha256.Sum256(raw)
	return hex.EncodeToString(sum[:]), nil
}

func (h *ShortTCNModelLabHandler) outputDir(interval string) string {
	interval = strings.TrimSpace(interval)
	if interval == "" {
		interval = "4h"
	}
	return filepath.Join(h.outputRoot, interval)
}

func (h *ShortTCNModelLabHandler) countKLines(ctx context.Context, symbol, interval string) (int64, error) {
	var count int64
	if err := h.db.WithContext(ctx).Model(&store.KLine{}).
		Where("symbol = ? AND interval = ?", symbol, interval).
		Count(&count).Error; err != nil {
		return 0, err
	}
	return count, nil
}

func (h *ShortTCNModelLabHandler) loadKLines(ctx context.Context, symbol, interval string) ([]store.KLine, error) {
	var rows []store.KLine
	if err := h.db.WithContext(ctx).
		Select("symbol", "interval", "open_time", "open", "high", "low", "close").
		Where("symbol = ? AND interval = ?", symbol, interval).
		Order("open_time ASC").
		Find(&rows).Error; err != nil {
		return nil, err
	}
	return rows, nil
}

func (h *ShortTCNModelLabHandler) requestFromQuery(c *gin.Context) shortTCNModelLabRequest {
	return normalizeShortTCNModelLabRequest(shortTCNModelLabRequest{
		Symbol:   c.DefaultQuery("symbol", "BTCUSDT"),
		Interval: c.DefaultQuery("interval", "4h"),
	})
}

func normalizeShortTCNModelLabRequest(req shortTCNModelLabRequest) shortTCNModelLabRequest {
	req.Symbol = strings.ToUpper(strings.TrimSpace(req.Symbol))
	if req.Symbol == "" {
		req.Symbol = "BTCUSDT"
	}
	req.Interval = strings.ToLower(strings.TrimSpace(req.Interval))
	if req.Interval == "" {
		req.Interval = "4h"
	}
	cfg := shorttcnlab.DefaultConfig(req.Interval)
	if req.MinRows <= 0 {
		req.MinRows = cfg.InputLength + cfg.MaxHoldBars + 2
	}
	return req
}

func priceBarsFromKLines(rows []store.KLine) []shorttcnlab.PriceBar {
	bars := make([]shorttcnlab.PriceBar, 0, len(rows))
	for _, row := range rows {
		bars = append(bars, shorttcnlab.PriceBar{
			Symbol:    row.Symbol,
			Timeframe: row.Interval,
			OpenTime:  row.OpenTime,
			Open:      row.Open,
			High:      row.High,
			Low:       row.Low,
			Close:     row.Close,
		})
	}
	return bars
}

func (h *ShortTCNModelLabHandler) tryStart() bool {
	h.mu.Lock()
	defer h.mu.Unlock()
	if h.running {
		return false
	}
	h.running = true
	return true
}

func (h *ShortTCNModelLabHandler) finish() {
	h.mu.Lock()
	h.running = false
	h.mu.Unlock()
}

func (h *ShortTCNModelLabHandler) isRunning() bool {
	h.mu.Lock()
	defer h.mu.Unlock()
	return h.running
}
