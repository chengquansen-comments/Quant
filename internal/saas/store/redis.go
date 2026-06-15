package store

import (
	"context"
	"fmt"
	"strings"
	"sync"
	"time"

	saasconfig "quantsaas/internal/saas/config"

	"github.com/redis/go-redis/v9"
)

type Redis struct {
	client *redis.Client
	memory *memoryRedis
}

func NewRedis(cfg saasconfig.RedisConfig) (*Redis, error) {
	if strings.EqualFold(strings.TrimSpace(cfg.Address), "memory") {
		return &Redis{memory: newMemoryRedis()}, nil
	}

	client := redis.NewClient(&redis.Options{
		Addr:     cfg.Address,
		Username: cfg.Username,
		Password: cfg.Password,
		DB:       cfg.DB,
	})

	if err := client.Ping(context.Background()).Err(); err != nil {
		_ = client.Close()
		return nil, fmt.Errorf("ping redis: %w", err)
	}

	return &Redis{client: client}, nil
}

func (r *Redis) Get(ctx context.Context, key string) (string, error) {
	if r.memory != nil {
		return r.memory.Get(key)
	}
	return r.client.Get(ctx, key).Result()
}

func (r *Redis) Set(ctx context.Context, key string, value any, ttl time.Duration) error {
	if r.memory != nil {
		return r.memory.Set(key, value, ttl)
	}
	return r.client.Set(ctx, key, value, ttl).Err()
}

func (r *Redis) Del(ctx context.Context, key string) error {
	if r.memory != nil {
		r.memory.Del(key)
		return nil
	}
	return r.client.Del(ctx, key).Err()
}

func (r *Redis) Close() error {
	if r == nil || r.client == nil {
		return nil
	}
	return r.client.Close()
}

func (r *Redis) Raw() *redis.Client {
	if r == nil {
		return nil
	}
	return r.client
}

type memoryRedis struct {
	mu      sync.Mutex
	entries map[string]memoryRedisEntry
}

type memoryRedisEntry struct {
	value     string
	expiresAt time.Time
}

func newMemoryRedis() *memoryRedis {
	return &memoryRedis{entries: make(map[string]memoryRedisEntry)}
}

func (m *memoryRedis) Get(key string) (string, error) {
	m.mu.Lock()
	defer m.mu.Unlock()

	entry, ok := m.entries[key]
	if !ok {
		return "", redis.Nil
	}
	if !entry.expiresAt.IsZero() && time.Now().After(entry.expiresAt) {
		delete(m.entries, key)
		return "", redis.Nil
	}
	return entry.value, nil
}

func (m *memoryRedis) Set(key string, value any, ttl time.Duration) error {
	m.mu.Lock()
	defer m.mu.Unlock()

	var expiresAt time.Time
	if ttl > 0 {
		expiresAt = time.Now().Add(ttl)
	}
	m.entries[key] = memoryRedisEntry{
		value:     redisValueString(value),
		expiresAt: expiresAt,
	}
	return nil
}

func redisValueString(value any) string {
	switch v := value.(type) {
	case string:
		return v
	case []byte:
		return string(v)
	default:
		return fmt.Sprint(v)
	}
}

func (m *memoryRedis) Del(key string) {
	m.mu.Lock()
	defer m.mu.Unlock()

	delete(m.entries, key)
}
