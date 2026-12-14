package auth

import (
	"errors"
	"fmt"
	"log/slog"
	"net/http"
	"strings"
	"time"

	"ngkos/api/internal/config"
	"ngkos/api/internal/database"
	"ngkos/api/internal/http/httpx"
	"ngkos/api/internal/http/middleware"
)

// HandlerMiddlewares holds optional per-route middlewares for auth endpoints.
type HandlerMiddlewares struct {
	Auth              middleware.Middleware
	RegisterRateLimit middleware.Middleware
	LoginRateLimit    middleware.Middleware
}

// Handler exposes HTTP endpoints for authentication, sessions, and CLI API tokens.
type Handler struct {
	svc        *Service
	logger     *slog.Logger
	authMW     middleware.Middleware
	registerRL middleware.Middleware
	loginRL    middleware.Middleware
}

// NewHandler constructs an auth Handler backed by svc and explicit per-route middlewares.
func NewHandler(svc *Service, logger *slog.Logger, mws HandlerMiddlewares) *Handler {
	if logger == nil {
		logger = slog.Default()
	}
	return &Handler{
		svc:        svc,
		logger:     logger,
		authMW:     mws.Auth,
		registerRL: mws.RegisterRateLimit,
		loginRL:    mws.LoginRateLimit,
	}
}

// RegisterRoutes registers public and authenticated /auth/* endpoints explicitly on mux.
func (h *Handler) RegisterRoutes(mux *http.ServeMux) {
	mux.HandleFunc("GET /auth/onboarding", h.OnboardingStatus)
	mux.Handle("POST /auth/register", middleware.Wrap(h.Register, h.registerRL))
	mux.Handle("POST /auth/login", middleware.Wrap(h.Login, h.loginRL))
	mux.HandleFunc("POST /auth/refresh", h.Refresh)
	mux.HandleFunc("POST /auth/logout", h.Logout)
	mux.Handle("POST /auth/password-reset/request", middleware.Wrap(h.RequestPasswordReset, h.loginRL))
	mux.HandleFunc("POST /auth/password-reset/confirm", h.ConfirmPasswordReset)

	mux.Handle("GET /auth/me", middleware.Wrap(h.Me, h.authMW))
	mux.Handle("GET /me", middleware.Wrap(h.Me, h.authMW))

	mux.Handle("GET /auth/tokens", middleware.Wrap(h.ListTokens, h.authMW))
	mux.Handle("POST /auth/tokens", middleware.Wrap(h.CreateToken, h.authMW))
	mux.Handle("DELETE /auth/tokens/{tokenId}", middleware.Wrap(h.RevokeToken, h.authMW))

	mux.Handle("GET /auth/api-keys", middleware.Wrap(h.ListTokens, h.authMW))
	mux.Handle("POST /auth/api-keys", middleware.Wrap(h.CreateToken, h.authMW))
	mux.Handle("DELETE /auth/api-keys/{apiKeyId}", middleware.Wrap(h.RevokeAPIKey, h.authMW))
}

// OnboardingStatus handles GET /api/v1/auth/onboarding.
func (h *Handler) OnboardingStatus(w http.ResponseWriter, r *http.Request) {
	res, err := h.svc.OnboardingStatus(r.Context())
	if err != nil {
		h.handleError(w, r, err)
		return
	}
	httpx.Ok(w, res)
}

// Register handles POST /api/v1/auth/register.
func (h *Handler) Register(w http.ResponseWriter, r *http.Request) {
	var req RegisterRequest
	if err := httpx.DecodeJSON(w, r, &req); err != nil {
		httpx.Error(w, http.StatusBadRequest, "BAD_REQUEST", "Request body harus berupa JSON yang valid.")
		return
	}

	res, err := h.svc.Register(r.Context(), req, ClientMetadata{
		IPAddress: middleware.ClientIP(r),
		UserAgent: r.UserAgent(),
	})
	if err != nil {
		h.handleError(w, r, err)
		return
	}

	setSessionCookie(w, h.svc.CookieConfig(), res.SessionToken, res.ExpiresAt)
	httpx.Created(w, res.Response)
}

// Login handles POST /api/v1/auth/login.
func (h *Handler) Login(w http.ResponseWriter, r *http.Request) {
	var req LoginRequest
	if err := httpx.DecodeJSON(w, r, &req); err != nil {
		httpx.Error(w, http.StatusBadRequest, "BAD_REQUEST", "Request body harus berupa JSON yang valid.")
		return
	}

	res, err := h.svc.Login(r.Context(), req, ClientMetadata{
		IPAddress: middleware.ClientIP(r),
		UserAgent: r.UserAgent(),
	})
	if err != nil {
		h.handleError(w, r, err)
		return
	}

	setSessionCookie(w, h.svc.CookieConfig(), res.SessionToken, res.ExpiresAt)
	httpx.Ok(w, res.Response)
}

// Logout handles POST /api/v1/auth/logout.
func (h *Handler) Logout(w http.ResponseWriter, r *http.Request) {
	cfg := h.svc.CookieConfig()
	if cookie, err := r.Cookie(cfg.CookieName); err == nil {
		if err := h.svc.Logout(r.Context(), cookie.Value); err != nil {
			h.handleError(w, r, err)
			return
		}
	}

	clearSessionCookie(w, cfg)
	httpx.NoContent(w)
}

// Refresh handles POST /api/v1/auth/refresh.
func (h *Handler) Refresh(w http.ResponseWriter, r *http.Request) {
	var req RefreshRequest
	if err := httpx.DecodeJSON(w, r, &req); err != nil {
		httpx.Error(w, http.StatusBadRequest, "BAD_REQUEST", "Request body harus berupa JSON yang valid.")
		return
	}

	res, err := h.svc.Refresh(r.Context(), req)
	if err != nil {
		h.handleError(w, r, err)
		return
	}
	httpx.Ok(w, res)
}

// Me handles GET /api/v1/auth/me and GET /api/v1/me.
func (h *Handler) Me(w http.ResponseWriter, r *http.Request) {
	principal := middleware.PrincipalFromContext(r.Context())
	res, err := h.svc.Me(r.Context(), principal)
	if err != nil {
		h.handleError(w, r, err)
		return
	}
	httpx.Ok(w, res)
}

// ListTokens handles GET /api/v1/auth/tokens and GET /api/v1/auth/api-keys.
func (h *Handler) ListTokens(w http.ResponseWriter, r *http.Request) {
	principal := middleware.PrincipalFromContext(r.Context())
	if principal == nil {
		httpx.Error(w, http.StatusUnauthorized, "UNAUTHORIZED", "Autentikasi diperlukan.")
		return
	}

	items, err := h.svc.ListAPITokens(r.Context(), principal.UserID)
	if err != nil {
		h.handleError(w, r, err)
		return
	}
	httpx.Ok(w, ListTokensResponse{Items: items})
}

// CreateToken handles POST /api/v1/auth/tokens and POST /api/v1/auth/api-keys.
func (h *Handler) CreateToken(w http.ResponseWriter, r *http.Request) {
	principal := middleware.PrincipalFromContext(r.Context())
	if principal == nil {
		httpx.Error(w, http.StatusUnauthorized, "UNAUTHORIZED", "Autentikasi diperlukan.")
		return
	}

	var req CreateTokenRequest
	if err := httpx.DecodeJSON(w, r, &req); err != nil {
		httpx.Error(w, http.StatusBadRequest, "BAD_REQUEST", "Request body harus berupa JSON yang valid.")
		return
	}

	created, err := h.svc.CreateAPIToken(r.Context(), principal.UserID, req)
	if err != nil {
		h.handleError(w, r, err)
		return
	}

	w.Header().Set("Location", fmt.Sprintf("/api/v1/auth/tokens/%d", created.APIKey.ID))
	httpx.Created(w, created)
}

// RevokeToken handles DELETE /api/v1/auth/tokens/{tokenId}.
func (h *Handler) RevokeToken(w http.ResponseWriter, r *http.Request) {
	h.revokeTokenByParam(w, r, "tokenId")
}

// RevokeAPIKey handles DELETE /api/v1/auth/api-keys/{apiKeyId}.
func (h *Handler) RevokeAPIKey(w http.ResponseWriter, r *http.Request) {
	h.revokeTokenByParam(w, r, "apiKeyId")
}

func (h *Handler) revokeTokenByParam(w http.ResponseWriter, r *http.Request, param string) {
	principal := middleware.PrincipalFromContext(r.Context())
	if principal == nil {
		httpx.Error(w, http.StatusUnauthorized, "UNAUTHORIZED", "Autentikasi diperlukan.")
		return
	}

	tokenID, ok := httpx.ParseIDParam(w, r, param)
	if !ok {
		return
	}

	if err := h.svc.RevokeAPIToken(r.Context(), principal.UserID, tokenID); err != nil {
		h.handleError(w, r, err)
		return
	}
	httpx.NoContent(w)
}

// RequestPasswordReset handles POST /api/v1/auth/password-reset/request.
func (h *Handler) RequestPasswordReset(w http.ResponseWriter, r *http.Request) {
	var req PasswordResetRequest
	if err := httpx.DecodeJSON(w, r, &req); err != nil {
		httpx.Error(w, http.StatusBadRequest, "BAD_REQUEST", "Request body harus berupa JSON yang valid.")
		return
	}

	if _, err := h.svc.RequestPasswordReset(r.Context(), req.Email); err != nil {
		h.handleError(w, r, err)
		return
	}
	httpx.Ok(w, PasswordResetRequestResponse{
		Message: "Jika email terdaftar, instruksi reset password telah dikirim.",
	})
}

// ConfirmPasswordReset handles POST /api/v1/auth/password-reset/confirm.
func (h *Handler) ConfirmPasswordReset(w http.ResponseWriter, r *http.Request) {
	var req PasswordResetConfirmRequest
	if err := httpx.DecodeJSON(w, r, &req); err != nil {
		httpx.Error(w, http.StatusBadRequest, "BAD_REQUEST", "Request body harus berupa JSON yang valid.")
		return
	}

	if err := h.svc.ConfirmPasswordReset(r.Context(), req); err != nil {
		h.handleError(w, r, err)
		return
	}
	httpx.NoContent(w)
}

func (h *Handler) handleError(w http.ResponseWriter, r *http.Request, err error) {
	if httpx.WriteValidationError(w, err) {
		return
	}

	switch {
	case errors.Is(err, ErrInvalidCredentials):
		httpx.Error(w, http.StatusUnauthorized, "UNAUTHORIZED", "Email atau password tidak valid.")
	case errors.Is(err, ErrUnauthorized):
		httpx.Error(w, http.StatusUnauthorized, "UNAUTHORIZED", "Sesi, token JWT, atau API key tidak valid atau sudah kedaluwarsa.")
	case errors.Is(err, ErrRateLimited):
		httpx.Error(w, http.StatusTooManyRequests, "RATE_LIMITED", "Terlalu banyak percobaan login gagal. Coba lagi nanti.")
	case errors.Is(err, ErrJWTDisabled):
		httpx.Error(w, http.StatusBadRequest, "JWT_DISABLED", "Mode JWT belum dikonfigurasi pada server.")
	case errors.Is(err, ErrRegistrationClosed):
		httpx.Error(w, http.StatusForbidden, "REGISTRATION_CLOSED", "Pendaftaran akun ditutup karena akun utama sudah terdaftar.")
	case errors.Is(err, database.ErrNotFound):
		httpx.Error(w, http.StatusNotFound, "NOT_FOUND", "Data tidak ditemukan.")
	case errors.Is(err, database.ErrConflict):
		httpx.Error(w, http.StatusConflict, "CONFLICT", "Email sudah terdaftar.")
	default:
		h.logger.ErrorContext(r.Context(), "auth handler error", "error", err)
		httpx.Error(w, http.StatusInternalServerError, "INTERNAL_ERROR", "Terjadi kesalahan pada server.")
	}
}

func setSessionCookie(w http.ResponseWriter, cfg config.SessionConfig, token string, expiresAt time.Time) {
	if strings.TrimSpace(token) == "" {
		return
	}
	http.SetCookie(w, &http.Cookie{
		Name:     cfg.CookieName,
		Value:    token,
		Path:     "/",
		Domain:   cfg.CookieDomain,
		Expires:  expiresAt.UTC(),
		MaxAge:   int(time.Until(expiresAt).Seconds()),
		HttpOnly: true,
		Secure:   cfg.CookieSecure,
		SameSite: parseCookieSameSite(cfg.CookieSameSite),
	})
}

func clearSessionCookie(w http.ResponseWriter, cfg config.SessionConfig) {
	http.SetCookie(w, &http.Cookie{
		Name:     cfg.CookieName,
		Value:    "",
		Path:     "/",
		Domain:   cfg.CookieDomain,
		Expires:  time.Unix(0, 0).UTC(),
		MaxAge:   -1,
		HttpOnly: true,
		Secure:   cfg.CookieSecure,
		SameSite: parseCookieSameSite(cfg.CookieSameSite),
	})
}

func parseCookieSameSite(v string) http.SameSite {
	switch strings.ToLower(strings.TrimSpace(v)) {
	case "strict":
		return http.SameSiteStrictMode
	case "none":
		return http.SameSiteNoneMode
	default:
		return http.SameSiteLaxMode
	}
}
