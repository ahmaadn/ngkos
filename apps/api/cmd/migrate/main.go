// Command migrate runs Goose database migrations and optional seed data against Turso or SQLite.
package main

import (
	"context"
	"flag"
	"fmt"
	"os"
	"os/signal"
	"strconv"
	"syscall"

	"ngkos/api/internal/config"
	"ngkos/api/internal/database"
	"ngkos/api/migrations"
)

func main() {
	if err := run(os.Args[1:]); err != nil {
		fmt.Fprintf(os.Stderr, "ngkos-migrate: %v\n", err)
		os.Exit(1)
	}
}

func run(args []string) error {
	fs := flag.NewFlagSet("migrate", flag.ContinueOnError)
	withSeed := fs.Bool("seed", false, "also apply default seed data after `up`")
	if err := fs.Parse(args); err != nil {
		return err
	}

	cmd := "status"
	rest := fs.Args()
	if len(rest) > 0 {
		cmd = rest[0]
		rest = rest[1:]
	}
	if len(rest) > 0 {
		filtered := rest[:0]
		for _, arg := range rest {
			if arg == "-seed" || arg == "--seed" {
				*withSeed = true
				continue
			}
			filtered = append(filtered, arg)
		}
		rest = filtered
	}

	cfg, err := config.Load()
	if err != nil {
		return fmt.Errorf("load config: %w", err)
	}

	ctx, stop := signal.NotifyContext(context.Background(), os.Interrupt, syscall.SIGTERM)
	defer stop()

	db, err := database.Open(ctx, cfg.Database)
	if err != nil {
		return fmt.Errorf("open database: %w", err)
	}
	defer db.Close()

	if !db.Dialect().IsSQLiteCompatible() {
		return fmt.Errorf("goose migrations only support turso/sqlite drivers, got %q", db.Dialect())
	}

	if syncDB := db.Sync(); syncDB != nil {
		if _, err := syncDB.Pull(ctx); err != nil {
			return fmt.Errorf("pull turso sync state: %w", err)
		}
	}

	mutated := false
	switch cmd {
	case "up":
		results, err := migrations.Up(ctx, db.SQL())
		if err != nil {
			return fmt.Errorf("goose up: %w", err)
		}
		for _, r := range results {
			fmt.Printf("applied %s (%s)\n", r.Source.Path, r.Duration)
		}
		if len(results) == 0 {
			fmt.Println("no pending migrations")
		}
		if *withSeed {
			if err := migrations.Seed(ctx, db.SQL()); err != nil {
				return fmt.Errorf("seed: %w", err)
			}
			fmt.Println("applied default seed data")
		}
		mutated = len(results) > 0 || *withSeed

	case "down":
		res, err := migrations.Down(ctx, db.SQL())
		if err != nil {
			return fmt.Errorf("goose down: %w", err)
		}
		if res != nil {
			fmt.Printf("rolled back %s (%s)\n", res.Source.Path, res.Duration)
			mutated = true
		}

	case "down-to":
		if len(rest) != 1 {
			return fmt.Errorf("usage: migrate down-to <version>")
		}
		target, err := strconv.ParseInt(rest[0], 10, 64)
		if err != nil || target < 0 {
			return fmt.Errorf("invalid target version %q", rest[0])
		}
		results, err := migrations.DownTo(ctx, db.SQL(), target)
		if err != nil {
			return fmt.Errorf("goose down-to %d: %w", target, err)
		}
		for _, r := range results {
			fmt.Printf("rolled back %s (%s)\n", r.Source.Path, r.Duration)
		}
		mutated = len(results) > 0

	case "status":
		statuses, err := migrations.Status(ctx, db.SQL())
		if err != nil {
			return fmt.Errorf("goose status: %w", err)
		}
		for _, st := range statuses {
			appliedAt := "-"
			if !st.AppliedAt.IsZero() {
				appliedAt = st.AppliedAt.Format("2006-01-02 15:04:05")
			}
			fmt.Printf("%-8s %-6d %-32s %s\n", st.State, st.Source.Version, st.Source.Path, appliedAt)
		}

	case "version":
		ver, err := migrations.Version(ctx, db.SQL())
		if err != nil {
			return fmt.Errorf("goose version: %w", err)
		}
		fmt.Printf("version: %d\n", ver)

	case "seed":
		if err := migrations.Seed(ctx, db.SQL()); err != nil {
			return fmt.Errorf("seed: %w", err)
		}
		fmt.Println("applied default seed data")
		mutated = true

	default:
		return fmt.Errorf("unknown command %q (expected: up, down, down-to <ver>, status, version, seed)", cmd)
	}

	if mutated {
		if syncDB := db.Sync(); syncDB != nil {
			if err := syncDB.Push(ctx); err != nil {
				return fmt.Errorf("push turso sync state: %w", err)
			}
		}
	}

	return nil
}
