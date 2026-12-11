// Package health implements the service health check module.
package health

// Status represents the GET /health response payload.
type Status struct {
	Status        string `json:"status"`
	APIVersion    string `json:"api_version"`
	SchemaVersion int    `json:"schema_version"`
}
