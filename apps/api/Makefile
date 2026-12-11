.PHONY: run build test vet fmt migrate-up migrate-up-seed migrate-down migrate-down-to migrate-status migrate-version migrate-seed

run:
	go run ./cmd/api

build:
	go build -ldflags '-s -w' -o bin/ngkos-api ./cmd/api

test:
	go test -race ./...

vet:
	go vet ./...

fmt:
	gofmt -s -w .

migrate-up:
	go run ./cmd/migrate up

migrate-up-seed:
	go run ./cmd/migrate up -seed

migrate-down:
	go run ./cmd/migrate down

migrate-down-to:
	go run ./cmd/migrate down-to $(or $(VERSION),0)

migrate-status:
	go run ./cmd/migrate status

migrate-version:
	go run ./cmd/migrate version

migrate-seed:
	go run ./cmd/migrate seed
