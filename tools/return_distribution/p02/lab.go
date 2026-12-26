//go:build quantlab

// Offline historical research only. One isolated GORM Lab lease, two workers.
package main

import (
	"bufio"
	"context"
	"crypto/sha256"
	"encoding/json"
	"fmt"
	"gorm.io/gorm"
	"os"
	"os/exec"
	"path/filepath"
	"quantsaas/internal/saas/config"
	"quantsaas/internal/saas/researchops"
	"quantsaas/internal/saas/store"
	"time"
)

const base = "data/local/return_distribution/p02-v1"

func worker(ctx context.Context, db *gorm.DB, owner, market, stage string) error {
	p, err := os.ReadFile("tools/return_distribution/p02/rules.json")
	if err != nil {
		return err
	}
	digest := fmt.Sprintf("%x", sha256.Sum256(p))
	task := store.AutoResearchTask{RequestKey: "p02-v1-" + market, Profile: "P02-return-path", Plan: p,
		Objective: "双向收益与路径研究", PlanHash: digest, Total: 13, Status: "running"}
	if err = db.Where("request_key = ?", task.RequestKey).FirstOrCreate(&task).Error; err != nil {
		return err
	}
	if task.PlanHash != digest {
		return fmt.Errorf("task changed")
	}
	cmd := exec.CommandContext(ctx, "python", "-B", "-m", "tools.return_distribution.p02", base, market, stage)
	cmd.Env = append(os.Environ(), "OPENBLAS_NUM_THREADS=1", "MKL_NUM_THREADS=1", "OMP_NUM_THREADS=1")
	out, err := cmd.StdoutPipe()
	if err != nil {
		return err
	}
	cmd.Stderr = os.Stderr
	if err = cmd.Start(); err != nil {
		return err
	}
	scan := bufio.NewScanner(out)
	started := time.Now()
	for scan.Scan() {
		var r struct {
			Stage  string
			Year   int
			File   string
			SHA256 string
		}
		if err = json.Unmarshal(scan.Bytes(), &r); err != nil {
			break
		}
		raw, readErr := os.ReadFile(filepath.Join(base, market, r.File))
		if readErr != nil || fmt.Sprintf("%x", sha256.Sum256(raw)) != r.SHA256 {
			err = fmt.Errorf("receipt mismatch")
			break
		}
		var count int64
		err = db.Model(&store.AutoResearchAttempt{}).Where("task_id=? AND data_version=? AND status=?", task.ID, r.SHA256, "recorded").Count(&count).Error
		if err != nil {
			break
		}
		if count == 0 {
			step := store.AutoResearchAttempt{TaskID: task.ID, Step: task.Cursor + 1, Stage: r.Stage,
				Hypothesis: r.File, Status: "recorded", Lease: owner, DataVersion: r.SHA256,
				Result: append([]byte(nil), scan.Bytes()...), ElapsedMS: time.Since(started).Milliseconds()}
			task.Cursor++
			err = db.Transaction(func(tx *gorm.DB) error {
				if e := tx.Create(&step).Error; e != nil {
					return e
				}
				return tx.Model(&task).Updates(map[string]any{"cursor": task.Cursor, "status": "running"}).Error
			})
			if err != nil {
				break
			}
		}
		fmt.Println(market, r.Year, r.Stage, r.SHA256[:12])
		started = time.Now()
	}
	if err == nil {
		err = scan.Err()
	}
	if err != nil {
		_ = cmd.Process.Kill()
	}
	waitErr := cmd.Wait()
	if err == nil {
		err = waitErr
	}
	if err != nil {
		db.Create(&store.AutoResearchAttempt{TaskID: task.ID, Step: task.Cursor + 1, Stage: stage, Status: "failed", Lease: owner, Reason: err.Error()})
		return err
	}
	status := "checkpointed"
	if stage == "review" {
		status = "reviewed"
	}
	return db.Model(&task).Update("status", status).Error
}
func execute() error {
	if len(os.Args) != 2 || (os.Args[1] != "L1" && os.Args[1] != "review") {
		return fmt.Errorf("expected L1 or review")
	}
	if err := os.MkdirAll(base, 0755); err != nil {
		return err
	}
	path, err := filepath.Abs(filepath.Join(base, "lab.db"))
	if err != nil {
		return err
	}
	db, err := store.NewDB(config.DatabaseConfig{DSN: "sqlite:" + filepath.ToSlash(path)})
	if err != nil {
		return err
	}
	defer db.Close()
	ctx, cancel := context.WithCancel(context.Background())
	defer cancel()
	owner := fmt.Sprintf("p02-%d-%d", os.Getpid(), time.Now().UnixNano())
	take := func() bool { ok, e := researchops.Lease(ctx, db.DB, owner, time.Now().UTC()); return ok && e == nil }
	if !take() {
		return fmt.Errorf("Lab lease unavailable")
	}
	defer researchops.Release(context.Background(), db.DB, owner)
	jobs := make(chan error, 2)
	for _, m := range []string{"crypto", "equity"} {
		go func(market string) { jobs <- worker(ctx, db.DB, owner, market, os.Args[1]) }(m)
	}
	timer := time.NewTicker(time.Minute)
	defer timer.Stop()
	var failure error
	for pending := 2; pending > 0; {
		select {
		case e := <-jobs:
			pending--
			if e != nil {
				failure = e
			}
		case <-timer.C:
			if !take() {
				cancel()
				failure = fmt.Errorf("Lab lease lost")
			}
		}
	}
	return failure
}
func main() {
	if err := execute(); err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(1)
	}
}
