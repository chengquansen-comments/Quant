package auth

import (
	"errors"
	"fmt"
	"sync"
	"time"

	"github.com/golang-jwt/jwt/v5"
)

var (
	ErrServiceNotConfigured = errors.New("auth service is not configured")

	defaultMu      sync.RWMutex
	defaultService *Service
)

type Service struct {
	issuer string
	secret []byte
	ttl    time.Duration
}

type Claims struct {
	UserID uint   `json:"user_id"`
	Role   string `json:"role"`
	jwt.RegisteredClaims
}

func NewService(secret string, ttl time.Duration, issuer string) (*Service, error) {
	if secret == "" {
		return nil, errors.New("jwt secret is required")
	}
	if ttl <= 0 {
		return nil, errors.New("jwt ttl must be greater than 0")
	}
	if issuer == "" {
		return nil, errors.New("jwt issuer is required")
	}

	return &Service{
		issuer: issuer,
		secret: []byte(secret),
		ttl:    ttl,
	}, nil
}

func Configure(secret string, ttl time.Duration, issuer string) error {
	service, err := NewService(secret, ttl, issuer)
	if err != nil {
		return err
	}

	defaultMu.Lock()
	defer defaultMu.Unlock()
	defaultService = service
	return nil
}

func SignToken(userID uint, role string) (string, error) {
	service, err := configuredService()
	if err != nil {
		return "", err
	}
	return service.SignToken(userID, role)
}

func ParseToken(tokenStr string) (*Claims, error) {
	service, err := configuredService()
	if err != nil {
		return nil, err
	}
	return service.ParseToken(tokenStr)
}

func (s *Service) SignToken(userID uint, role string) (string, error) {
	now := time.Now().UTC()
	claims := Claims{
		UserID: userID,
		Role:   role,
		RegisteredClaims: jwt.RegisteredClaims{
			Issuer:    s.issuer,
			Subject:   fmt.Sprintf("%d", userID),
			IssuedAt:  jwt.NewNumericDate(now),
			NotBefore: jwt.NewNumericDate(now),
			ExpiresAt: jwt.NewNumericDate(now.Add(s.ttl)),
		},
	}

	token := jwt.NewWithClaims(jwt.SigningMethodHS256, claims)
	return token.SignedString(s.secret)
}

func (s *Service) ParseToken(tokenStr string) (*Claims, error) {
	claims := &Claims{}
	token, err := jwt.ParseWithClaims(tokenStr, claims, func(token *jwt.Token) (any, error) {
		if token.Method != jwt.SigningMethodHS256 {
			return nil, fmt.Errorf("unexpected signing method: %s", token.Method.Alg())
		}
		return s.secret, nil
	}, jwt.WithIssuer(s.issuer))
	if err != nil {
		return nil, fmt.Errorf("parse token: %w", err)
	}
	if !token.Valid {
		return nil, errors.New("token is invalid")
	}
	return claims, nil
}

func configuredService() (*Service, error) {
	defaultMu.RLock()
	defer defaultMu.RUnlock()
	if defaultService == nil {
		return nil, ErrServiceNotConfigured
	}
	return defaultService, nil
}
