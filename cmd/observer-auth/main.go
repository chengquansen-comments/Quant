package main

import (
	"crypto/sha256"
	"encoding/json"
	"fmt"
	"golang.org/x/crypto/bcrypt"
	"gorm.io/driver/sqlite"
	"gorm.io/gorm"
	"gorm.io/gorm/logger"
	"io"
	"os"
	"path/filepath"
	"quantsaas/internal/saas/store"
)

func main() {
	var q struct {
		Email, Password string
		UID             int64
	}
	dec := json.NewDecoder(io.LimitReader(os.Stdin, 8192))
	dec.DisallowUnknownFields()
	if dec.Decode(&q) != nil || dec.Decode(new(any)) != io.EOF || q.UID <= 0 || q.Email == "" || q.Password == "" {
		os.Exit(2)
	}
	// No service startup or migrations. Verify the local login against the existing
	// SaaS account and both independently stored manual route bindings.
	path, err := filepath.Abs("data/local/quantsaas.db")
	if err != nil {
		os.Exit(3)
	}
	db, err := gorm.Open(sqlite.Dialector{DriverName: "sqlite", DSN: "file:" + filepath.ToSlash(path) + "?mode=ro"}, &gorm.Config{Logger: logger.Default.LogMode(logger.Silent)})
	if err != nil {
		os.Exit(4)
	}
	sql, err := db.DB()
	if err != nil {
		os.Exit(5)
	}
	defer sql.Close()
	var user store.User
	if db.Where("email = ? AND is_active = ?", q.Email, true).Take(&user).Error != nil || user.ID == 0 || bcrypt.CompareHashAndPassword([]byte(user.PasswordHash), []byte(q.Password)) != nil {
		os.Exit(6)
	}
	for _, m := range []any{&store.ManualUMOrder{}, &store.ManualSOXSOrder{}} {
		var ids []int64
		if db.Model(m).Distinct("account_uid").Where("user_id = ?", user.ID).Pluck("account_uid", &ids).Error != nil || len(ids) != 1 || ids[0] != q.UID {
			os.Exit(7)
		}
	}
	fmt.Printf("%x", sha256.Sum256([]byte(fmt.Sprintf("readonly/%d/%d", user.ID, q.UID))))
}
