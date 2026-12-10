// Package repository defines persistence abstractions and sentinel errors decoupled from storage drivers.
package repository

import "errors"

var (
	// ErrNotFound indicates the requested record does not exist.
	ErrNotFound = errors.New("record not found")
	// ErrConflict indicates a uniqueness or business-state conflict.
	ErrConflict = errors.New("record conflict")
	// ErrForeignKey indicates a referenced parent record is missing or still in use.
	ErrForeignKey = errors.New("foreign key constraint failed")
)
