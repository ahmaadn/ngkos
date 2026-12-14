// Package app wires application modules and builds the HTTP server.
package app

import (
	"context"
	"errors"
	"fmt"
	"log/slog"
	"net/http"

	"ngkos/api/internal/config"
	"ngkos/api/internal/database"
	"ngkos/api/internal/http/middleware"
	"ngkos/api/internal/http/router"
	"ngkos/api/internal/mailer"
	"ngkos/api/internal/modules/auth"
	"ngkos/api/internal/modules/books"
	"ngkos/api/internal/modules/categories"
	"ngkos/api/internal/modules/health"
	"ngkos/api/internal/securities"
)

// Container holds the wired application components.
type Container struct {
	Config     *config.Config
	Logger     *slog.Logger
	DB         database.DB
	Syncer     *database.AutoSyncer
	Mailer     mailer.Sender
	Auth       *auth.Service
	Books      *books.Service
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

	var syncer *database.AutoSyncer
	if activeSync, ok := database.ActiveSyncer(db); ok {
		syncer = database.NewAutoSyncer(activeSync, logger, database.AutoSyncConfig{
			Interval:    cfg.Database.SyncInterval,
			Timeout:     cfg.Database.SyncTimeout,
			PushOnWrite: cfg.Database.SyncPushOnWrite,
		})
		if pulled, err := syncer.Pull(ctx); err != nil {
			logger.WarnContext(ctx, "initial turso cloud pull failed; continuing with local replica", "error", err)
		} else {
			logger.InfoContext(ctx, "turso cloud sync active",
				"pulled_changes", pulled,
				"sync_interval", cfg.Database.SyncInterval.String(),
				"push_on_write", cfg.Database.SyncPushOnWrite,
			)
		}
	}

	if cfg.Database.AutoMigrate {
		applied, err := database.MigrateCount(ctx, db)
		if err != nil {
			_ = db.Close()
			return nil, fmt.Errorf("migrate database: %w", err)
		}
		if applied > 0 && syncer != nil {
			if err := syncer.Push(ctx); err != nil {
				logger.WarnContext(ctx, "post-migration turso cloud push failed", "applied", applied, "error", err)
			} else {
				logger.InfoContext(ctx, "pushed auto-migrations to turso cloud", "applied", applied)
			}
		}
	}

	jwtMgr, err := securities.NewJWTManager(cfg.Auth.JWT)
	if err != nil {
		_ = db.Close()
		return nil, fmt.Errorf("init jwt manager: %w", err)
	}
	apiKeyMgr := securities.NewAPIKeyManager(cfg.Auth.APIKey)
	emailSender := mailer.New(cfg.Email, logger)

	// Modules
	authRepo := auth.NewRepository(db)
	authSvc := auth.NewService(authRepo, jwtMgr, apiKeyMgr, cfg.Auth).WithMailer(emailSender, cfg.Email)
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

	bookRepo := books.NewRepository(db)
	bookSvc := books.NewService(bookRepo)
	bookHandler := books.NewHandler(bookSvc, logger, authMW)

	categoryRepo := categories.NewRepository(db)
	categorySvc := categories.NewService(categoryRepo)
	categoryHandler := categories.NewHandler(categorySvc, logger, authMW)

	healthSvc := health.NewService(cfg.APIVersion, cfg.SchemaVersion, db)
	healthHandler := health.NewHandler(healthSvc)

	var afterWrite func(context.Context) error
	if syncer != nil && syncer.PushOnWriteEnabled() {
		afterWrite = syncer.Push
	}

	httpHandler := router.New(router.Dependencies{
		Modules: []router.RouteRegistrar{
			healthHandler,
			authHandler,
			bookHandler,
			categoryHandler,
		},
		Logger:         logger,
		AllowedOrigins: cfg.AllowedOrigins,
		AfterWrite:     afterWrite,
	})

	syncer.Start()

	return &Container{
		Config:     cfg,
		Logger:     logger,
		DB:         db,
		Syncer:     syncer,
		Mailer:     emailSender,
		Auth:       authSvc,
		Books:      bookSvc,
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
	if c == nil {
		return nil
	}
	var errs []error
	if c.Syncer != nil {
		ctx, cancel := context.WithTimeout(context.Background(), c.Config.Database.SyncTimeout)
		defer cancel()
		if err := c.Syncer.Stop(ctx); err != nil {
			errs = append(errs, err)
		}
	}
	if c.DB != nil {
		if err := c.DB.Close(); err != nil {
			errs = append(errs, err)
		}
	}
	return errors.Join(errs...)
}
