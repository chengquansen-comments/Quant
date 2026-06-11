package store

import (
	"database/sql"
	"fmt"
	"strings"
	"time"

	saasconfig "quantsaas/internal/saas/config"

	"gorm.io/driver/postgres"
	"gorm.io/driver/sqlite"
	"gorm.io/gorm"
	_ "modernc.org/sqlite"
)

type DB struct {
	*gorm.DB
	sqlDB *sql.DB
}

func NewDB(cfg saasconfig.DatabaseConfig) (*DB, error) {
	dsn := cfg.EffectiveDSN()
	dialector, label := dialectorForDSN(dsn)
	gormDB, err := gorm.Open(dialector, &gorm.Config{})
	if err != nil {
		return nil, fmt.Errorf("open %s: %w", label, err)
	}

	sqlDB, err := gormDB.DB()
	if err != nil {
		return nil, fmt.Errorf("unwrap sql db: %w", err)
	}

	if cfg.MaxOpenConns > 0 {
		sqlDB.SetMaxOpenConns(cfg.MaxOpenConns)
	} else if label == "sqlite" {
		sqlDB.SetMaxOpenConns(1)
	}
	if cfg.MaxIdleConns > 0 {
		sqlDB.SetMaxIdleConns(cfg.MaxIdleConns)
	} else if label == "sqlite" {
		sqlDB.SetMaxIdleConns(1)
	}
	if cfg.ConnMaxLifetimeMinutes > 0 {
		sqlDB.SetConnMaxLifetime(time.Duration(cfg.ConnMaxLifetimeMinutes) * time.Minute)
	}

	if label == "sqlite" {
		if _, err := sqlDB.Exec("PRAGMA busy_timeout = 30000"); err != nil {
			_ = sqlDB.Close()
			return nil, fmt.Errorf("configure sqlite busy timeout: %w", err)
		}
		if _, err := sqlDB.Exec("PRAGMA journal_mode = WAL"); err != nil {
			_ = sqlDB.Close()
			return nil, fmt.Errorf("configure sqlite journal mode: %w", err)
		}
		if _, err := sqlDB.Exec("PRAGMA wal_autocheckpoint = 100"); err != nil {
			_ = sqlDB.Close()
			return nil, fmt.Errorf("configure sqlite wal checkpoint: %w", err)
		}
	}

	if err := sqlDB.Ping(); err != nil {
		_ = sqlDB.Close()
		return nil, fmt.Errorf("ping %s: %w", label, err)
	}

	if err := gormDB.AutoMigrate(allModels()...); err != nil {
		_ = sqlDB.Close()
		return nil, fmt.Errorf("auto-migrate schema: %w", err)
	}

	return &DB{
		DB:    gormDB,
		sqlDB: sqlDB,
	}, nil
}

func dialectorForDSN(dsn string) (gorm.Dialector, string) {
	if path, ok := sqlitePathFromDSN(dsn); ok {
		return sqlite.Dialector{DriverName: "sqlite", DSN: path}, "sqlite"
	}
	return postgres.Open(dsn), "postgres"
}

func sqlitePathFromDSN(dsn string) (string, bool) {
	trimmed := strings.TrimSpace(dsn)
	if strings.HasPrefix(trimmed, "sqlite://") {
		return strings.TrimPrefix(trimmed, "sqlite://"), true
	}
	if strings.HasPrefix(trimmed, "sqlite:") {
		return strings.TrimPrefix(trimmed, "sqlite:"), true
	}
	return "", false
}

func (db *DB) Close() error {
	if db == nil || db.sqlDB == nil {
		return nil
	}
	return db.sqlDB.Close()
}
