package books

import (
	"context"
	"errors"
)

// ErrLastBookDelete indicates a user attempted to delete their only remaining cashbook.
var ErrLastBookDelete = errors.New("minimal satu buku kas harus tersisa")

// Service orchestrates cashbook operations for authenticated users.
type Service struct {
	repo      Repository
	validator *Validator
}

// NewService constructs a books Service.
func NewService(repo Repository) *Service {
	return &Service{
		repo:      repo,
		validator: NewValidator(),
	}
}

// List returns active cashbooks owned by userID.
func (s *Service) List(ctx context.Context, userID int64) ([]Book, error) {
	return s.repo.ListByUser(ctx, userID)
}

// Create validates input and creates a new cashbook owned by userID.
func (s *Service) Create(ctx context.Context, userID int64, req CreateRequest) (*Book, error) {
	in, err := s.validator.ValidateCreate(req)
	if err != nil {
		return nil, err
	}
	return s.repo.Create(ctx, userID, in)
}

// Update validates input and updates a cashbook owned by userID.
func (s *Service) Update(ctx context.Context, userID, bookID int64, req UpdateRequest) (*Book, error) {
	in, err := s.validator.ValidateUpdate(req)
	if err != nil {
		return nil, err
	}
	return s.repo.Update(ctx, userID, bookID, in)
}

// Delete removes a cashbook owned by userID unless it is their last remaining book.
func (s *Service) Delete(ctx context.Context, userID, bookID int64) error {
	return s.repo.Delete(ctx, userID, bookID)
}
