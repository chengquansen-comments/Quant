package store

import "testing"

func TestMemoryRedisStoresByteSliceAsRawString(t *testing.T) {
	redis := newMemoryRedis()
	if err := redis.Set("json", []byte(`{"id":237}`), 0); err != nil {
		t.Fatalf("set memory redis: %v", err)
	}

	got, err := redis.Get("json")
	if err != nil {
		t.Fatalf("get memory redis: %v", err)
	}
	if got != `{"id":237}` {
		t.Fatalf("expected raw JSON string, got %q", got)
	}
}
