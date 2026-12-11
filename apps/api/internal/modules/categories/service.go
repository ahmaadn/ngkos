package categories

import "context"

// Service orchestrates validation and persistence for category operations.
type Service struct {
	repo      Repository
	validator *Validator
}

// NewService constructs a category Service backed by repo.
func NewService(repo Repository) *Service {
	return &Service{
		repo:      repo,
		validator: NewValidator(),
	}
}

// List validates query filters and returns matching categories.
func (s *Service) List(ctx context.Context, q ListQuery) ([]Category, error) {
	filter, err := s.validator.ValidateListQuery(q)
	if err != nil {
		return nil, err
	}
	return s.repo.List(ctx, filter)
}

// GetByID returns a single category by its ID.
func (s *Service) GetByID(ctx context.Context, id int64) (*Category, error) {
	return s.repo.GetByID(ctx, id)
}

// Create validates input and persists a new category.
func (s *Service) Create(ctx context.Context, req CreateRequest) (*Category, error) {
	in, err := s.validator.ValidateCreate(req)
	if err != nil {
		return nil, err
	}
	return s.repo.Create(ctx, in)
}

// Update validates partial update input and updates the category.
func (s *Service) Update(ctx context.Context, id int64, req UpdateRequest) (*Category, error) {
	in, err := s.validator.ValidateUpdate(req)
	if err != nil {
		return nil, err
	}
	return s.repo.Update(ctx, id, in)
}

// Delete removes a category by its ID.
func (s *Service) Delete(ctx context.Context, id int64) error {
	return s.repo.Delete(ctx, id)
}
