package config

import (
	"errors"
	"fmt"
	"os"
	"strings"

	"github.com/goccy/go-yaml"
)

type AppRole string

const (
	AppRoleSaaS AppRole = "saas"
	AppRoleLab  AppRole = "lab"
	AppRoleDev  AppRole = "dev"
)

type Config struct {
	AppRole  AppRole        `yaml:"app_role"`
	Database DatabaseConfig `yaml:"database"`
	Redis    RedisConfig    `yaml:"redis"`
	JWT      JWTConfig      `yaml:"jwt"`
	Server   ServerConfig   `yaml:"server"`
}

type DatabaseConfig struct {
	Host                   string `yaml:"host"`
	Port                   int    `yaml:"port"`
	User                   string `yaml:"user"`
	Password               string `yaml:"password"`
	Name                   string `yaml:"name"`
	SSLMode                string `yaml:"ssl_mode"`
	DSN                    string `yaml:"dsn"`
	MaxOpenConns           int    `yaml:"max_open_conns"`
	MaxIdleConns           int    `yaml:"max_idle_conns"`
	ConnMaxLifetimeMinutes int    `yaml:"conn_max_lifetime_minutes"`
}

type RedisConfig struct {
	Address  string `yaml:"address"`
	Username string `yaml:"username"`
	Password string `yaml:"password"`
	DB       int    `yaml:"db"`
}

type JWTConfig struct {
	Issuer     string `yaml:"issuer"`
	Secret     string `yaml:"secret"`
	TTLMinutes int    `yaml:"ttl_minutes"`
}

type ServerConfig struct {
	Host                string `yaml:"host"`
	Port                int    `yaml:"port"`
	ReadTimeoutSeconds  int    `yaml:"read_timeout_seconds"`
	WriteTimeoutSeconds int    `yaml:"write_timeout_seconds"`
	IdleTimeoutSeconds  int    `yaml:"idle_timeout_seconds"`
}

func Load(path string) (*Config, error) {
	raw, err := os.ReadFile(path)
	if err != nil {
		return nil, fmt.Errorf("read config: %w", err)
	}

	cfg := defaultConfig()
	if err := yaml.Unmarshal([]byte(os.ExpandEnv(string(raw))), &cfg); err != nil {
		return nil, fmt.Errorf("unmarshal config: %w", err)
	}

	cfg.applyEnvFallbacks()
	if err := cfg.Validate(); err != nil {
		return nil, err
	}

	return &cfg, nil
}

func (c Config) Validate() error {
	if err := c.AppRole.Validate(); err != nil {
		return err
	}
	if err := c.Database.Validate(); err != nil {
		return err
	}
	if err := c.Redis.Validate(); err != nil {
		return err
	}
	if err := c.JWT.Validate(); err != nil {
		return err
	}
	if err := c.Server.Validate(); err != nil {
		return err
	}
	return nil
}

func (r AppRole) Validate() error {
	switch r {
	case AppRoleSaaS, AppRoleLab, AppRoleDev:
		return nil
	default:
		return fmt.Errorf("invalid app_role %q: must be one of saas, lab, dev", r)
	}
}

func (c DatabaseConfig) Validate() error {
	if strings.TrimSpace(c.DSN) != "" {
		return nil
	}
	if strings.TrimSpace(c.Host) == "" {
		return errors.New("database.host is required when database.dsn is empty")
	}
	if c.Port <= 0 {
		return errors.New("database.port must be greater than 0")
	}
	if strings.TrimSpace(c.User) == "" {
		return errors.New("database.user is required when database.dsn is empty")
	}
	if strings.TrimSpace(c.Name) == "" {
		return errors.New("database.name is required when database.dsn is empty")
	}
	return nil
}

func (c DatabaseConfig) EffectiveDSN() string {
	if strings.TrimSpace(c.DSN) != "" {
		return c.DSN
	}

	parts := []string{
		fmt.Sprintf("host=%s", c.Host),
		fmt.Sprintf("port=%d", c.Port),
		fmt.Sprintf("user=%s", c.User),
		fmt.Sprintf("dbname=%s", c.Name),
		fmt.Sprintf("sslmode=%s", c.SSLMode),
	}
	if strings.TrimSpace(c.Password) != "" {
		parts = append(parts, fmt.Sprintf("password=%s", c.Password))
	}
	return strings.Join(parts, " ")
}

func (c RedisConfig) Validate() error {
	if strings.TrimSpace(c.Address) == "" {
		return errors.New("redis.address is required")
	}
	return nil
}

func (c JWTConfig) Validate() error {
	if strings.TrimSpace(c.Issuer) == "" {
		return errors.New("jwt.issuer is required")
	}
	if strings.TrimSpace(c.Secret) == "" {
		return errors.New("jwt.secret is required; inject it via environment variable")
	}
	if c.TTLMinutes <= 0 {
		return errors.New("jwt.ttl_minutes must be greater than 0")
	}
	return nil
}

func (c ServerConfig) Validate() error {
	if strings.TrimSpace(c.Host) == "" {
		return errors.New("server.host is required")
	}
	if c.Port <= 0 {
		return errors.New("server.port must be greater than 0")
	}
	return nil
}

func (c ServerConfig) Address() string {
	return fmt.Sprintf("%s:%d", c.Host, c.Port)
}

func defaultConfig() Config {
	return Config{
		AppRole: AppRoleDev,
		Database: DatabaseConfig{
			Host:                   "127.0.0.1",
			Port:                   5432,
			User:                   "quantsaas",
			Name:                   "quantsaas",
			SSLMode:                "disable",
			MaxOpenConns:           20,
			MaxIdleConns:           10,
			ConnMaxLifetimeMinutes: 30,
		},
		Redis: RedisConfig{
			Address: "127.0.0.1:6379",
			DB:      0,
		},
		JWT: JWTConfig{
			Issuer:     "quantsaas",
			TTLMinutes: 1440,
		},
		Server: ServerConfig{
			Host:                "0.0.0.0",
			Port:                8080,
			ReadTimeoutSeconds:  10,
			WriteTimeoutSeconds: 10,
			IdleTimeoutSeconds:  60,
		},
	}
}

func (c *Config) applyEnvFallbacks() {
	if c.AppRole == "" {
		c.AppRole = AppRole(os.Getenv("APP_ROLE"))
	}
	if c.Database.DSN == "" {
		c.Database.DSN = os.Getenv("DATABASE_DSN")
	}
	if c.Database.Password == "" {
		c.Database.Password = os.Getenv("DATABASE_PASSWORD")
	}
	if c.Redis.Address == "" || c.Redis.Address == "127.0.0.1:6379" {
		if value := os.Getenv("REDIS_ADDRESS"); value != "" {
			c.Redis.Address = value
		}
	}
	if c.Redis.Password == "" {
		c.Redis.Password = os.Getenv("REDIS_PASSWORD")
	}
	if c.JWT.Secret == "" {
		c.JWT.Secret = os.Getenv("JWT_SECRET")
	}
}
