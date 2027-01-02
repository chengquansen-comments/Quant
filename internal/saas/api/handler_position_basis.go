package api

import (
	"crypto/sha256"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"net"
	"net/http"
	"os"
	"path/filepath"
	"time"

	"github.com/gin-gonic/gin"
	"quantsaas/internal/quant/positionbasis"
	saasconfig "quantsaas/internal/saas/config"
)

type basisEnvelope struct {
	Owner   uint                `json:"owner"`
	Account int64               `json:"account"`
	Frame   positionbasis.Frame `json:"frame"`
}

// The local review process publishes a projection, not API keys or raw order history.
// Only the authenticated owner with a matching online Agent can read it.
type basisAccount interface{ ManualUMAccount(uint) (int64, error) }
type soxsBasisAccount interface {
	ManualSOXSAccount(uint) (int64, bool, int, error)
}

func basisBinding(hub any, owner uint) (int64, error) {
	var uid int64
	if agent, ok := hub.(basisAccount); ok {
		if u, e := agent.ManualUMAccount(owner); e == nil && u > 0 {
			uid = u
		}
	}
	if agent, ok := hub.(soxsBasisAccount); ok {
		if u, _, _, e := agent.ManualSOXSAccount(owner); e == nil && u > 0 {
			if uid > 0 && uid != u {
				return 0, errors.New("两个 Agent 绑定账户不同")
			}
			uid = u
		}
	}
	if uid <= 0 {
		return 0, errors.New("请先连接已绑定币安统一账户的本机 Agent")
	}
	return uid, nil
}

func basisFrame(root string, owner uint, uid int64, now time.Time) (positionbasis.Frame, error) {
	var zero positionbasis.Frame
	input := filepath.Join(root, "data", "local", "soxs_template", "private", "position-basis", fmt.Sprintf("%d-%d.json", owner, uid))
	file, err := os.Open(input)
	if err != nil {
		return zero, errors.New("未找到当前账户的检阅快照，请先完成只读同步")
	}
	defer file.Close()
	var doc basisEnvelope
	dec := json.NewDecoder(io.LimitReader(file, 4<<20))
	dec.DisallowUnknownFields()
	if dec.Decode(&doc) != nil || dec.Decode(&struct{}{}) != io.EOF || doc.Owner != owner || doc.Account != uid {
		return zero, errors.New("检阅快照格式或账户归属不符")
	}
	f := doc.Frame
	var role struct {
		Strategy     string `json:"strategy"`
		Registration string `json:"registration"`
	}
	raw, err := os.ReadFile(filepath.Join(root, "runbooks", "official-portfolio-review.json"))
	if err != nil || json.Unmarshal(raw, &role) != nil || role.Strategy != f.Strategy || role.Registration != f.Registration {
		return zero, errors.New("当前正式策略与检阅快照不符，需重新检阅")
	}
	if age := now.UnixMilli() - f.AsOf; age < 0 || age >= int64(15*time.Minute/time.Millisecond) {
		return zero, errors.New("检阅快照超过有效时限，请同步实仓和在途")
	}
	return f, nil
}

func registerPositionBasis(group *gin.RouterGroup, hub any, root string) {
	group.POST("/account-holdings/position-basis", AppRoleRequired(saasconfig.AppRoleSaaS), func(c *gin.Context) {
		c.Header("Cache-Control", "no-store")
		owner := currentUserID(c)
		host, _, parseErr := net.SplitHostPort(c.Request.RemoteAddr)
		if owner == 0 || parseErr != nil || !net.ParseIP(host).IsLoopback() {
			c.JSON(http.StatusForbidden, gin.H{"error": "仅允许已登录的本机账户试算"})
			return
		}
		var selection positionbasis.Selection
		decoder := json.NewDecoder(http.MaxBytesReader(c.Writer, c.Request.Body, 2048))
		decoder.DisallowUnknownFields()
		if c.ContentType() != "application/json" || decoder.Decode(&selection) != nil || decoder.Decode(&struct{}{}) != io.EOF || selection.Validate() != nil {
			c.JSON(http.StatusBadRequest, gin.H{"error": "请选择统一账户权益，或填写入市日期和正数初始资金"})
			return
		}
		uid, err := basisBinding(hub, owner)
		if err != nil {
			c.JSON(http.StatusConflict, gin.H{"error": err.Error()})
			return
		}
		f, err := basisFrame(root, owner, uid, time.Now())
		if err != nil {
			c.JSON(http.StatusConflict, gin.H{"error": err.Error()})
			return
		}
		preview, err := positionbasis.Calculate(f, selection)
		if err != nil {
			c.JSON(http.StatusUnprocessableEntity, gin.H{"error": err.Error()})
			return
		}
		// A basis can survive a quote refresh. A preview is tied to one owner, account and frame.
		// Neither ID is an order authorization.
		data, err := json.Marshal([]any{owner, uid, preview.BasisID, f})
		if err != nil {
			c.JSON(http.StatusInternalServerError, gin.H{"error": "无法核对试算输入"})
			return
		}
		c.JSON(http.StatusOK, struct {
			positionbasis.Preview
			PreviewID string `json:"preview_id"`
		}{preview, fmt.Sprintf("%x", sha256.Sum256(data))})
	})
}
