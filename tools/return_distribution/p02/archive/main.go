//go:build quantlab

// Bind already scored historical work to the isolated Lab, never to a live subscription.
package main

import (
	"bytes"
	"compress/gzip"
	"context"
	"crypto/sha256"
	"encoding/json"
	"fmt"
	"os"
	"path/filepath"
	"time"

	"gorm.io/gorm"
	"quantsaas/internal/saas/config"
	"quantsaas/internal/saas/researchops"
	"quantsaas/internal/saas/store"
)

const base = "data/local/return_distribution/p02-v1"

type record struct {
	Day              string
	Cutoff, Maturity int64
	Truth            []float64
	Path, Forecast   json.RawMessage
}
type fold struct {
	Asset, Key, Status string
	H, Year            int
	Rows               []record
}

func hash(b []byte) string { return fmt.Sprintf("%x", sha256.Sum256(b)) }
func recordYear(tx *gorm.DB, market string, year int, task store.AutoResearchTask) (int, error) {
	file := fmt.Sprintf("%d-L5.json.gz", year)
	raw, err := os.ReadFile(filepath.Join(base, market, file))
	if err != nil {
		return 0, err
	}
	digest := hash(raw)
	var attempt store.AutoResearchAttempt
	if err = tx.Where("task_id=? AND hypothesis=? AND data_version=? AND status=?", task.ID, file, digest, "recorded").First(&attempt).Error; err != nil {
		return 0, err
	}
	z, err := gzip.NewReader(bytes.NewReader(raw))
	if err != nil {
		return 0, err
	}
	defer z.Close()
	var folds map[string]fold
	if err = json.NewDecoder(z).Decode(&folds); err != nil {
		return 0, err
	}
	n := 0
	for key, f := range folds {
		if f.Status != "scored" {
			continue
		}
		id := hash([]byte(digest + "/" + key))
		var count int64
		if err = tx.Model(&store.PredictionLabel{}).Where("protocol=?", id).Count(&count).Error; err != nil {
			return 0, err
		}
		if count == int64(len(f.Rows)) {
			n += int(count)
			continue
		}
		now := time.Now().UTC()
		meta, _ := json.Marshal(map[string]any{"evidence": "historical_development_only", "model": f.Key, "fold": year, "source": digest, "rule": task.PlanHash})
		plan := store.PredictionProtocol{ID: id, Scope: fmt.Sprintf("P02-archive/%s/%d/%s", market, year, key),
			FrozenAt: task.CreatedAt, Start: f.Rows[0].Day, End: time.UnixMilli(f.Rows[len(f.Rows)-1].Maturity).UTC().Format(time.DateOnly), Plan: meta,
			NextCheck: time.Date(9999, 1, 1, 0, 0, 0, 0, time.UTC)}
		if err = tx.Create(&plan).Error; err != nil {
			return 0, err
		}
		captures := make([]store.PredictionCapture, len(f.Rows))
		for i, r := range f.Rows {
			if r.Maturity <= r.Cutoff || len(r.Truth) != 3 || len(r.Forecast) == 0 {
				return 0, fmt.Errorf("bad path %s", key)
			}
			captures[i] = store.PredictionCapture{Protocol: id, Day: r.Day, DecisionAt: r.Cutoff, LoggedAt: now,
				Status: "historical_development", Source: digest, Result: r.Forecast, Receipts: meta}
		}
		if err = tx.CreateInBatches(captures, 80).Error; err != nil {
			return 0, err
		}
		labels := make([]store.PredictionLabel, len(f.Rows))
		for i, r := range f.Rows {
			labels[i] = store.PredictionLabel{Capture: captures[i].ID, Protocol: id, Start: r.Cutoff, End: r.Maturity, Outcome: r.Truth[0], LoggedAt: time.Now().UTC(), Source: digest, Receipts: r.Path}
		}
		if err = tx.CreateInBatches(labels, 80).Error; err != nil {
			return 0, err
		}
		n += len(labels)
	}
	return n, nil
}
func run() error {
	path, err := filepath.Abs(filepath.Join(base, "lab.db"))
	if err != nil {
		return err
	}
	if _, err = os.Stat(path); err != nil {
		return err
	}
	db, err := store.NewDB(config.DatabaseConfig{DSN: "sqlite:" + filepath.ToSlash(path)})
	if err != nil {
		return err
	}
	defer db.Close()
	ctx := context.Background()
	owner := fmt.Sprintf("p02-archive-%d", os.Getpid())
	ok, err := researchops.Lease(ctx, db.DB, owner, time.Now().UTC())
	if err != nil || !ok {
		return fmt.Errorf("Lab lease unavailable")
	}
	defer researchops.Release(ctx, db.DB, owner)
	for _, market := range []string{"crypto", "equity"} {
		var task store.AutoResearchTask
		if err = db.Where("request_key=? AND status=?", "p02-v1-"+market, "reviewed").First(&task).Error; err != nil {
			return err
		}
		for _, year := range []int{2024, 2025} {
			var n int
			err = db.Transaction(func(tx *gorm.DB) error {
				rows, e := recordYear(tx, market, year, task)
				n = rows
				return e
			})
			if err != nil {
				return err
			}
			fmt.Println(market, year, "historical capture/label pairs", n)
		}
	}
	return nil
}
func main() {
	if err := run(); err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(1)
	}
}
