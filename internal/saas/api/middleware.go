package api

import (
	"net/http"
	"strings"

	"quantsaas/internal/saas/auth"
	saasconfig "quantsaas/internal/saas/config"

	"github.com/gin-gonic/gin"
)

const claimsContextKey = "auth_claims"

func AuthRequired() gin.HandlerFunc {
	return func(c *gin.Context) {
		header := strings.TrimSpace(c.GetHeader("Authorization"))
		if header == "" || !strings.HasPrefix(strings.ToLower(header), "bearer ") {
			c.AbortWithStatusJSON(http.StatusUnauthorized, gin.H{"error": "missing bearer token"})
			return
		}

		token := strings.TrimSpace(header[len("Bearer "):])
		claims, err := auth.ParseToken(token)
		if err != nil {
			c.AbortWithStatusJSON(http.StatusUnauthorized, gin.H{"error": "invalid token"})
			return
		}

		c.Set(claimsContextKey, claims)
		c.Next()
	}
}

func AppRoleRequired(role saasconfig.AppRole) gin.HandlerFunc {
	return func(c *gin.Context) {
		current, ok := c.Get("app_role")
		if !ok {
			c.AbortWithStatusJSON(http.StatusInternalServerError, gin.H{"error": "app_role not configured"})
			return
		}
		appRole, ok := current.(saasconfig.AppRole)
		if !ok {
			c.AbortWithStatusJSON(http.StatusInternalServerError, gin.H{"error": "app_role has invalid type"})
			return
		}
		if appRole != role && appRole != saasconfig.AppRoleDev {
			c.AbortWithStatusJSON(http.StatusForbidden, gin.H{"error": "route is not available in current app role"})
			return
		}
		c.Next()
	}
}

func currentClaims(c *gin.Context) *auth.Claims {
	value, ok := c.Get(claimsContextKey)
	if !ok {
		return nil
	}
	claims, ok := value.(*auth.Claims)
	if !ok {
		return nil
	}
	return claims
}

func currentUserID(c *gin.Context) uint {
	claims := currentClaims(c)
	if claims == nil {
		return 0
	}
	return claims.UserID
}
