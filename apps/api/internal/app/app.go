// Package app wires application modules and builds the HTTP server.
package app

import (
	"context"
	"fmt"
	"log/slog"
	"net/http"

	"ngkos/api/internal/config"
	"ngkos/api/internal/database"
	"ngkos/api/internal/http/middleware"
	"ngkos/api/internal/http/router"
	"ngkos/api/internal/modules/auth"
	"ngkos/api/internal/modules/categories"
	"ngkos/api/internal/modules/health"
	"ngkos/api/internal/securities"
)

// Container holds the wired application components.
type Container struct {
	Config     *config.Config
	Logger     *slog.Logger
	DB         database.DB
	Auth       *auth.Service
	Categories categories.Repository
	Handler    http.Handler
}

// New opens configured dependencies and wires the application container.
func New(ctx context.Context, cfg *config.Config, logger *slog.Logger) (*Container, error) {
	if cfg == nil {
		return nil, fmt.Errorf("config must not be nil")
	}
	if logger == nil {
		logger = slog.Default()
	}

	db, err := database.Open(ctx, cfg.Database)
	if err != nil {
		return nil, fmt.Errorf("init database: %w", err)
	}

	if cfg.Database.AutoMigrate {
		if err := database.Migrate(ctx, db); err != nil {
			_ = db.Close()
			return nil, fmt.Errorf("migrate database: %w", err)
		}
	}

	jwtMgr, err := securities.NewJWTManager(cfg.Auth.JWT)
	if err != nil {
		_ = db.Close()
		return nil, fmt.Errorf("init jwt manager: %w", err)
	}
	apiKeyMgr := securities.NewAPIKeyManager(cfg.Auth.APIKey)

	// Modules
	authRepo := auth.NewRepository(db)
	authSvc := auth.NewService(authRepo, jwtMgr, apiKeyMgr, cfg.Auth)
	authMW := middleware.RequireAuth(authSvc)
	registerRateLimit := middleware.RateLimit(middleware.RateLimitConfig{
		MaxRequests: cfg.Auth.RateLimit.RegisterMax,
		Window:      cfg.Auth.RateLimit.RegisterWindow,
		Message:     "Terlalu banyak percobaan registrasi. Coba lagi nanti.",
	})
	loginRateLimit := middleware.RateLimit(middleware.RateLimitConfig{
		MaxRequests: cfg.Auth.RateLimit.LoginMax,
		Window:      cfg.Auth.RateLimit.LoginWindow,
		Message:     "Terlalu banyak percobaan login. Coba lagi nanti.",
	})
	authHandler := auth.NewHandler(authSvc, logger, auth.HandlerMiddlewares{
		Auth:              authMW,
		RegisterRateLimit: registerRateLimit,
		LoginRateLimit:    loginRateLimit,
	})

	categoryRepo := categories.NewRepository(db)
	categorySvc := categories.NewService(categoryRepo)
	categoryHandler := categories.NewHandler(categorySvc, logger, authMW)

	healthSvc := health.NewService(cfg.APIVersion, cfg.SchemaVersion, db)
	healthHandler := health.NewHandler(healthSvc)

	httpHandler := router.New(router.Dependencies{
		Modules: []router.RouteRegistrar{
			healthHandler,
			authHandler,
			categoryHandler,
		},
		Logger:         logger,
		AllowedOrigins: cfg.AllowedOrigins,
	})

	return &Container{
		Config:     cfg,
		Logger:     logger,
		DB:         db,
		Auth:       authSvc,
		Categories: categoryRepo,
		Handler:    httpHandler,
	}, nil
}

// HTTPServer creates a configured *http.Server bound to the container's handler.
func (c *Container) HTTPServer() *http.Server {
	return &http.Server{
		Addr:              c.Config.Addr(),
		Handler:           c.Handler,
		ReadHeaderTimeout: c.Config.ReadHeaderTimeout,
		ReadTimeout:       c.Config.ReadTimeout,
		WriteTimeout:      c.Config.WriteTimeout,
		IdleTimeout:       c.Config.IdleTimeout,
	}
}

// Close releases resources held by the container.
func (c *Container) Close() error {
	if c == nil || c.DB == nil {
		return nil
	}
	return c.DB.Close()
}
