// Package httpx provides shared HTTP JSON encoding, decoding, and error envelope helpers.
package httpx

import (
	"bytes"
	"encoding/json"
	"errors"
	"io"
	"net/http"
)

const maxBodyBytes int64 = 1 << 20 // 1 MiB

// ErrorDetail describes a field-level validation failure.
type ErrorDetail struct {
	Field  string `json:"field"`
	Reason string `json:"reason"`
}

// ErrorBody matches the API error payload contract.
type ErrorBody struct {
	Code    string        `json:"code"`
	Message string        `json:"message"`
	Details []ErrorDetail `json:"details,omitempty"`
}

// ErrorResponse wraps ErrorBody in the top-level error envelope.
type ErrorResponse struct {
	Error ErrorBody `json:"error"`
}

// JSON writes v as JSON with the given HTTP status code.
func JSON(w http.ResponseWriter, status int, v any) {
	var buf bytes.Buffer
	if err := json.NewEncoder(&buf).Encode(v); err != nil {
		w.Header().Set("Content-Type", "application/json; charset=utf-8")
		w.WriteHeader(http.StatusInternalServerError)
		_, _ = w.Write([]byte(`{"error":{"code":"INTERNAL_ERROR","message":"Gagal memformat respons JSON."}}` + "\n"))
		return
	}
	w.Header().Set("Content-Type", "application/json; charset=utf-8")
	w.WriteHeader(status)
	_, _ = w.Write(buf.Bytes())
}

// Error writes a standardized JSON ErrorResponse.
func Error(w http.ResponseWriter, status int, code, message string, details ...ErrorDetail) {
	body := ErrorBody{
		Code:    code,
		Message: message,
	}
	if len(details) > 0 {
		body.Details = details
	}
	JSON(w, status, ErrorResponse{Error: body})
}

// Ok writes data as JSON with an HTTP 200 OK status.
func Ok(w http.ResponseWriter, data interface{}) {
	JSON(w, http.StatusOK, data)
}

// Created writes data as JSON with an HTTP 201 Created status.
func Created(w http.ResponseWriter, data interface{}) {
	JSON(w, http.StatusCreated, data)
}

// NoContent writes an HTTP 204 No Content status without a response body.
func NoContent(w http.ResponseWriter) {
	w.WriteHeader(http.StatusNoContent)
}

// DecodeJSON decodes a single JSON object from r into dst, rejecting unknown fields and trailing data.
func DecodeJSON(w http.ResponseWriter, r *http.Request, dst any) error {
	r.Body = http.MaxBytesReader(w, r.Body, maxBodyBytes)
	dec := json.NewDecoder(r.Body)
	dec.DisallowUnknownFields()

	if err := dec.Decode(dst); err != nil {
		return err
	}
	if err := dec.Decode(&struct{}{}); !errors.Is(err, io.EOF) {
		return errors.New("request body must contain a single JSON value")
	}
	return nil
}
