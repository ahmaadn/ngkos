// Package app wires application modules and builds the HTTP server.
package app

import (
	"context"
	"fmt"
	"log/slog"
	"net/http"

	"ngkos/api/internal/config"
	"ngkos/api/internal/database"
	"ngkos/api/internal/http/router"
	"ngkos/api/internal/modules/categories"
	"ngkos/api/internal/modules/health"
)

// Container holds the wired application components.
type Container struct {
	Config     *config.Config
	Logger     *slog.Logger
	DB         database.DB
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

	// Modules
	categoryRepo := categories.NewRepository(db)
	categorySvc := categories.NewService(categoryRepo)
	categoryHandler := categories.NewHandler(categorySvc, logger)

	healthSvc := health.NewService(cfg.APIVersion, cfg.SchemaVersion, db)
	healthHandler := health.NewHandler(healthSvc)

	httpHandler := router.New(router.Dependencies{
		Modules: []router.RouteRegistrar{
			healthHandler,
			categoryHandler,
		},
		Logger:         logger,
		AllowedOrigins: cfg.AllowedOrigins,
	})

	return &Container{
		Config:     cfg,
		Logger:     logger,
		DB:         db,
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
