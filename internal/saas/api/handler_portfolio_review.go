package api

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"net"
	"net/http"
	"regexp"
	"time"

	"github.com/gin-gonic/gin"
	"gorm.io/gorm"
	"gorm.io/gorm/clause"
	"quantsaas/internal/quant/positionbasis"
	"quantsaas/internal/saas/config"
	"quantsaas/internal/saas/store"
)

type portfolioCommand struct {
	Revision  *uint64              `json:"revision"`
	Policy    positionbasis.Policy `json:"policy"`
	Portion   string               `json:"portion_percent"`
	PreviewID string               `json:"preview_id,omitempty"`
	RequestID string               `json:"request_id,omitempty"`
}
type portfolioOwner struct {
	user uint
	uid  int64
}
type fundingView struct {
	Revision         uint64                `json:"revision"`
	Strategy         string                `json:"strategy"`
	Registration     string                `json:"registration"`
	Policy           positionbasis.Policy  `json:"policy"`
	NeedsSwitch      bool                  `json:"needs_switch"`
	PreviousStrategy string                `json:"previous_strategy,omitempty"`
	PreviousCapital  string                `json:"previous_capital,omitempty"`
	PreviousDay      string                `json:"previous_day,omitempty"`
	CarryAvailable   bool                  `json:"carry_available"`
	LastPaper        *positionbasis.Review `json:"last_paper,omitempty"`
	Day              string                `json:"day"`
	OrdersEnabled    bool                  `json:"orders_enabled"`
}

var paperKey = regexp.MustCompile(`^[a-zA-Z0-9_-]{8,64}$`)

func (a portfolioOwner) rows(tx *gorm.DB) *gorm.DB {
	return tx.Where("user_id = ? AND account_uid = ?", a.user, a.uid)
}
func (a portfolioOwner) current(tx *gorm.DB, f positionbasis.Frame, lock bool) (store.PortfolioFundingRevision, fundingView, error) {
	var row store.PortfolioFundingRevision
	v := fundingView{Strategy: f.Strategy, Registration: f.Registration, Policy: positionbasis.DefaultPolicy(), Day: f.Day}
	query := a.rows(tx).Order("revision DESC")
	if lock {
		query = query.Clauses(clause.Locking{Strength: "UPDATE"})
	}
	err := query.Take(&row).Error
	if errors.Is(err, gorm.ErrRecordNotFound) {
		return row, v, nil
	}
	if err != nil {
		return row, v, err
	}
	v.Revision = row.Revision
	if err = json.Unmarshal(row.Policy, &v.Policy); err != nil {
		return row, v, err
	}
	if row.Registration != f.Registration || row.Strategy != f.Strategy {
		v.NeedsSwitch = true
		v.PreviousStrategy = row.Strategy
		var mark store.PortfolioCapitalMark
		if err = tx.Where("funding_id = ?", row.ID).Take(&mark).Error; err != nil {
			return row, v, err
		}
		v.PreviousCapital = mark.Capital
		v.PreviousDay = mark.Day
		// Without proof of the old final close, never substitute the real wallet.
		v.CarryAvailable = mark.Day == f.Day && mark.AsOf <= f.AsOf && mark.Receipt != ""
		v.Policy.Mode = positionbasis.Manual
		v.Policy.Selection = positionbasis.Selection{Mode: positionbasis.Dated, Date: f.Day}
		if v.CarryAvailable {
			v.Policy.Selection.Seed = mark.Capital
		}
	}
	return row, v, nil
}

func samePolicy(x, y positionbasis.Policy) bool {
	a, _ := json.Marshal(x)
	b, _ := json.Marshal(y)
	return string(a) == string(b)
}

func markCapital(tx *gorm.DB, id uint, p positionbasis.Review) error {
	mark := store.PortfolioCapitalMark{FundingID: id, Day: p.Day, Capital: p.Capital, AsOf: p.AsOf, Receipt: p.Receipt}
	return tx.Clauses(clause.OnConflict{Columns: []clause.Column{{Name: "funding_id"}},
		DoUpdates: clause.AssignmentColumns([]string{"day", "capital", "as_of", "receipt"}),
		Where:     clause.Where{Exprs: []clause.Expression{clause.Expr{SQL: "portfolio_capital_marks.as_of < excluded.as_of AND portfolio_capital_marks.day <= excluded.day"}}},
	}).Create(&mark).Error
}

func (a portfolioOwner) paper(tx *gorm.DB, key, preview string) (*positionbasis.Review, error) {
	var row store.PortfolioPaperBatch
	e := a.rows(tx).Where("request_id = ? OR preview_id = ?", key, preview).Take(&row).Error
	if errors.Is(e, gorm.ErrRecordNotFound) {
		return nil, nil
	}
	if e != nil {
		return nil, e
	}
	if row.PreviewID != preview {
		return nil, errors.New("请求号已用于其他预览，请重新核对")
	}
	var p positionbasis.Review
	if err := json.Unmarshal(row.Result, &p); err != nil {
		return nil, err
	}
	return &p, nil
}

// Explicitly injected isolated services must never fall back to a disk projection.
type portfolioSource interface {
	Fence(*gorm.DB) error
	StagePaper(*gorm.DB, store.PortfolioPaperBatch, positionbasis.Review) error
	ReviewFrame(context.Context, *gorm.DB, uint, int64, positionbasis.Selection) (positionbasis.Frame, error)
}

func registerPortfolioReview(parent *gin.RouterGroup, db *store.DB, hub any, root string) {
	g := parent.Group("/portfolio-review", AppRoleRequired(config.AppRoleSaaS))
	handler := func(action string) gin.HandlerFunc {
		return func(c *gin.Context) {
			c.Header("Cache-Control", "no-store")
			fail := func(code int, msg string) { c.JSON(code, gin.H{"error": msg}) }
			host, _, err := net.SplitHostPort(c.Request.RemoteAddr)
			user := currentUserID(c)
			if user == 0 || err != nil || !net.ParseIP(host).IsLoopback() {
				fail(403, "仅限已认证的本机用户")
				return
			}
			if db == nil || db.DB == nil {
				fail(503, "资金版本存储暂不可用")
				return
			}
			uid, err := basisBinding(hub, user)
			if err != nil {
				fail(409, err.Error())
				return
			}
			a := portfolioOwner{user, uid}
			var cmd portfolioCommand
			if action != "current" {
				dec := json.NewDecoder(http.MaxBytesReader(c.Writer, c.Request.Body, 16384))
				dec.DisallowUnknownFields()
				if c.ContentType() != "application/json" || dec.Decode(&cmd) != nil || dec.Decode(&struct{}{}) != io.EOF || cmd.Revision == nil {
					fail(400, "资金版本或请求格式不正确")
					return
				}
				if e := cmd.Policy.Validate(); e != nil {
					fail(400, e.Error())
					return
				}
				if action != "preview" && len(cmd.PreviewID) != 64 {
					fail(400, "请先获取有效预览")
					return
				}
				if action == "paper" && !paperKey.MatchString(cmd.RequestID) {
					fail(400, "缺少有效的模拟请求号")
					return
				}
			}
			tx := db.WithContext(c.Request.Context())
			if action == "paper" {
				existing, e := a.paper(tx, cmd.RequestID, cmd.PreviewID)
				if e != nil {
					fail(409, "重复请求冲突，未生成新批次")
					return
				}
				if existing != nil {
					if !samePolicy(existing.Policy, cmd.Policy) || existing.Portion != cmd.Portion || existing.Revision != *cmd.Revision {
						fail(409, "请求内容和已登记模拟批次不一致")
						return
					}
					c.JSON(200, gin.H{"status": "SIMULATED", "duplicate": true, "review": existing})
					return
				}
			}
			readFrame := func(conn *gorm.DB) (positionbasis.Frame, error) {
				if source, ok := hub.(portfolioSource); ok {
					return source.ReviewFrame(c.Request.Context(), conn, user, uid, cmd.Policy.Selection)
				}
				return basisFrame(root, user, uid, time.Now())
			}
			f, err := readFrame(tx)
			if err != nil {
				fail(409, err.Error())
				return
			}
			var result any
			var conflict string
			reject := func(msg string) error { conflict = msg; return errors.New("review conflict") }
			err = tx.Transaction(func(t *gorm.DB) error {
				if source, ok := hub.(portfolioSource); ok {
					if e := source.Fence(t); e != nil {
						return reject("模拟写入权限已切换，请刷新")
					}
				}
				row, view, e := a.current(t, f, action != "current")
				if e != nil {
					return e
				}
				if action == "current" {
					if row.ID != 0 && !view.NeedsSwitch {
						var paper store.PortfolioPaperBatch
						e = a.rows(t).Where("funding_id = ?", row.ID).Order("id DESC").Take(&paper).Error
						if e == nil {
							if e = json.Unmarshal(paper.Result, &view.LastPaper); e != nil {
								return e
							}
						} else if !errors.Is(e, gorm.ErrRecordNotFound) {
							return e
						}
					}
					result = view
					return nil
				}
				if *cmd.Revision != view.Revision {
					return reject("资金版本已更新，请刷新配置")
				}
				scope := fmt.Sprintf("%d:%d", user, uid)
				p, e := positionbasis.BuildReview(f, cmd.Policy, cmd.Portion, view.Revision, scope)
				if e != nil {
					return reject(e.Error())
				}
				if action == "preview" {
					if row.ID > 0 && !view.NeedsSwitch && samePolicy(view.Policy, cmd.Policy) {
						if e = markCapital(t, row.ID, p); e != nil {
							return e
						}
					}
					result = p
					return nil
				}
				if p.PreviewID != cmd.PreviewID {
					return reject("账户、资金或预览已变化，请重新检阅")
				}
				again, e := basisBinding(hub, user)
				if e != nil || again != uid {
					return reject("Agent 绑定变化，请重新检阅")
				}
				fresh, e := readFrame(t)
				if e != nil {
					return reject("快照已过期，请刷新")
				}
				p2, e := positionbasis.BuildReview(fresh, cmd.Policy, cmd.Portion, view.Revision, scope)
				if e != nil || p2.PreviewID != p.PreviewID {
					return reject("复核数据已变化，请重新检阅")
				}
				if action == "save" {
					body, e := json.Marshal(cmd.Policy)
					if e != nil {
						return e
					}
					n := store.PortfolioFundingRevision{UserID: user, AccountUID: uid, Revision: row.Revision + 1,
						Strategy: f.Strategy, Registration: f.Registration, Policy: body, SourcePreview: p.PreviewID}
					if view.NeedsSwitch && view.CarryAvailable && cmd.Policy.Selection == view.Policy.Selection {
						n.CarriedFrom = row.Revision
					}
					if e = t.Create(&n).Error; e != nil {
						return e
					}
					if e = markCapital(t, n.ID, p); e != nil {
						return e
					}
					result = gin.H{"revision": n.Revision, "carried_from": n.CarriedFrom, "orders_enabled": false}
					return nil
				}
				if row.ID == 0 || view.NeedsSwitch || !samePolicy(view.Policy, cmd.Policy) {
					return reject("先保存当前策略的资金设置并重新检阅")
				}
				valid := false
				for _, l := range p.Lines {
					if l.Allowed != "0" {
						valid = true
					}
				}
				if !valid {
					return reject("没有可模拟的净数量")
				}
				body, e := json.Marshal(p)
				if e != nil {
					return e
				}
				trial := store.PortfolioPaperBatch{UserID: user, AccountUID: uid, PreviewID: p.PreviewID, RequestID: cmd.RequestID, FundingID: row.ID, Result: body}
				inserted := t.Clauses(clause.OnConflict{DoNothing: true}).Create(&trial)
				if inserted.Error != nil {
					return inserted.Error
				}
				if inserted.RowsAffected == 0 {
					old, e := a.paper(t, cmd.RequestID, cmd.PreviewID)
					if e != nil || old == nil {
						return reject("重复请求冲突")
					}
					result = gin.H{"status": "SIMULATED", "duplicate": true, "review": old}
					return nil
				}
				if source, ok := hub.(portfolioSource); ok {
					if e := source.StagePaper(t, trial, p); e != nil {
						return reject("模拟逐单登记失败，整批回滚")
					}
				}
				result = gin.H{"status": "SIMULATED", "duplicate": false, "review": p}
				return nil
			})
			if err != nil {
				if conflict != "" {
					fail(http.StatusConflict, conflict)
					return
				}
				fail(http.StatusConflict, "资金配置或记录保存失败，请刷新核查")
				return
			}
			c.JSON(http.StatusOK, result)
		}
	}
	g.GET("/current", handler("current"))
	g.POST("/preview", handler("preview"))
	g.PUT("/funding", handler("save"))
	g.POST("/paper", handler("paper"))
}
