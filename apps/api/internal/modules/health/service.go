package health

import (
	"context"
	"errors"
	"fmt"
)

// ErrUnavailable indicates the database dependency cannot be reached.
var ErrUnavailable = errors.New("database unavailable")

// Service checks service liveness and builds health metadata.
type Service struct {
	apiVersion    string
	schemaVersion int
	db            Pinger
}

// NewService constructs a health Service with contract metadata and an optional database pinger.
func NewService(apiVersion string, schemaVersion int, db Pinger) *Service {
	return &Service{
		apiVersion:    apiVersion,
		schemaVersion: schemaVersion,
		db:            db,
	}
}

// Check verifies database connectivity and returns the current service health status.
func (s *Service) Check(ctx context.Context) (*Status, error) {
	if s.db != nil {
		if err := s.db.Ping(ctx); err != nil {
			return nil, fmt.Errorf("%w: %v", ErrUnavailable, err)
		}
	}

	return &Status{
		Status:        "ok",
		APIVersion:    s.apiVersion,
		SchemaVersion: s.schemaVersion,
	}, nil
}
