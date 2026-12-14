package auth

import (
	"strings"

	"github.com/go-playground/validator/v10"

	"ngkos/api/internal/http/httpx"
)

// Validator validates auth HTTP payloads.
type Validator struct {
	validate *validator.Validate
}

// NewValidator constructs an auth Validator.
func NewValidator() *Validator {
	return &Validator{validate: httpx.NewValidator()}
}

// ValidateRegister validates and normalizes RegisterRequest.
func (v *Validator) ValidateRegister(req RegisterRequest) (RegisterRequest, error) {
	req.Name = strings.TrimSpace(req.Name)
	req.Email = strings.ToLower(strings.TrimSpace(req.Email))
	if err := v.validate.Struct(req); err != nil {
		return RegisterRequest{}, &httpx.ValidationFailure{
			Message: "Input registrasi tidak valid.",
			Details: httpx.FormatValidationErrors(err),
		}
	}
	return req, nil
}

// ValidateLogin validates and normalizes LoginRequest.
func (v *Validator) ValidateLogin(req LoginRequest) (LoginRequest, error) {
	req.Email = strings.ToLower(strings.TrimSpace(req.Email))
	if err := v.validate.Struct(req); err != nil {
		return LoginRequest{}, &httpx.ValidationFailure{
			Message: "Input login tidak valid.",
			Details: httpx.FormatValidationErrors(err),
		}
	}
	return req, nil
}

// ValidateRefresh validates RefreshRequest.
func (v *Validator) ValidateRefresh(req RefreshRequest) (RefreshRequest, error) {
	req.RefreshToken = strings.TrimSpace(req.RefreshToken)
	if err := v.validate.Struct(req); err != nil {
		return RefreshRequest{}, &httpx.ValidationFailure{
			Message: "Refresh token wajib diisi.",
			Details: httpx.FormatValidationErrors(err),
		}
	}
	return req, nil
}

// ValidateCreateToken validates and normalizes CreateTokenRequest.
func (v *Validator) ValidateCreateToken(req CreateTokenRequest) (CreateTokenRequest, error) {
	req.Name = strings.TrimSpace(req.Name)
	if err := v.validate.Struct(req); err != nil {
		return CreateTokenRequest{}, &httpx.ValidationFailure{
			Message: "Input API token tidak valid.",
			Details: httpx.FormatValidationErrors(err),
		}
	}
	return req, nil
}

// ValidatePasswordResetRequest validates and normalizes PasswordResetRequest.
func (v *Validator) ValidatePasswordResetRequest(req PasswordResetRequest) (PasswordResetRequest, error) {
	req.Email = strings.ToLower(strings.TrimSpace(req.Email))
	if err := v.validate.Struct(req); err != nil {
		return PasswordResetRequest{}, &httpx.ValidationFailure{
			Message: "Input reset password tidak valid.",
			Details: httpx.FormatValidationErrors(err),
		}
	}
	return req, nil
}

// ValidatePasswordResetConfirm validates PasswordResetConfirmRequest.
func (v *Validator) ValidatePasswordResetConfirm(req PasswordResetConfirmRequest) (PasswordResetConfirmRequest, error) {
	req.Token = strings.TrimSpace(req.Token)
	if err := v.validate.Struct(req); err != nil {
		return PasswordResetConfirmRequest{}, &httpx.ValidationFailure{
			Message: "Input reset password tidak valid.",
			Details: httpx.FormatValidationErrors(err),
		}
	}
	return req, nil
}
