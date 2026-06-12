package api

import (
	"testing"

	saasconfig "quantsaas/internal/saas/config"
	"quantsaas/internal/saas/store"
)

func TestEffectiveInstanceQuotaRaisesOnlyDevMinimum(t *testing.T) {
	user := store.User{InstanceQuota: 1}

	devHandler := &InstanceHandler{appRole: saasconfig.AppRoleDev}
	if got := devHandler.effectiveInstanceQuota(user); got != 64 {
		t.Fatalf("expected dev quota floor 64, got %d", got)
	}

	saasHandler := &InstanceHandler{appRole: saasconfig.AppRoleSaaS}
	if got := saasHandler.effectiveInstanceQuota(user); got != 1 {
		t.Fatalf("expected saas quota to remain 1, got %d", got)
	}
}
