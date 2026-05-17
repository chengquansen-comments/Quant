package config

import (
	"fmt"
	"os"
	"strings"

	"github.com/goccy/go-yaml"
)

type AgentConfig struct {
	SaaSURL  string         `yaml:"saas_url"`
	Email    string         `yaml:"email"`
	Password string         `yaml:"password"`
	Exchange ExchangeConfig `yaml:"exchange"`
}

type ExchangeConfig struct {
	Name       string `yaml:"name"`
	APIKey     string `yaml:"api_key"`
	SecretKey  string `yaml:"secret_key"`
	Passphrase string `yaml:"passphrase"`
	Sandbox    bool   `yaml:"sandbox"`
}

func Load(path string) (*AgentConfig, error) {
	raw, err := os.ReadFile(path)
	if err != nil {
		return nil, fmt.Errorf("read agent config: %w", err)
	}

	cfg := AgentConfig{}
	if err := yaml.Unmarshal([]byte(os.ExpandEnv(string(raw))), &cfg); err != nil {
		return nil, fmt.Errorf("unmarshal agent config: %w", err)
	}

	if err := cfg.Validate(); err != nil {
		return nil, err
	}
	return &cfg, nil
}

func (c AgentConfig) Validate() error {
	if strings.TrimSpace(c.SaaSURL) == "" {
		return fmt.Errorf("saas_url is required")
	}
	if strings.TrimSpace(c.Email) == "" {
		return fmt.Errorf("email is required")
	}
	if strings.TrimSpace(c.Password) == "" {
		return fmt.Errorf("password is required")
	}
	if err := c.Exchange.Validate(); err != nil {
		return err
	}
	return nil
}

func (c ExchangeConfig) Validate() error {
	if strings.TrimSpace(c.Name) == "" {
		return fmt.Errorf("exchange.name is required")
	}
	if strings.TrimSpace(c.APIKey) == "" {
		return fmt.Errorf("exchange.api_key is required")
	}
	if strings.TrimSpace(c.SecretKey) == "" {
		return fmt.Errorf("exchange.secret_key is required")
	}
	if strings.TrimSpace(c.Passphrase) == "" {
		return fmt.Errorf("exchange.passphrase is required")
	}
	return nil
}
