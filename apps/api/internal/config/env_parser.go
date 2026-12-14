package config

import (
	"bufio"
	"fmt"
	"log/slog"
	"os"
	"strconv"
	"strings"
	"time"
)

type envParser struct {
	err error
}

func (p *envParser) str(key, fallback string) string {
	if v := strings.TrimSpace(os.Getenv(key)); v != "" {
		return v
	}
	return fallback
}

func (p *envParser) intMin(key string, fallback, minVal int) int {
	if p.err != nil {
		return 0
	}
	raw := strings.TrimSpace(os.Getenv(key))
	if raw == "" {
		return fallback
	}
	v, err := strconv.Atoi(raw)
	if err != nil {
		p.err = fmt.Errorf("%s must be an integer: %w", key, err)
		return 0
	}
	if v < minVal {
		if minVal == 1 {
			p.err = fmt.Errorf("%s must be greater than 0, got %d", key, v)
		} else {
			p.err = fmt.Errorf("%s must be >= %d, got %d", key, minVal, v)
		}
		return 0
	}
	return v
}

func (p *envParser) bool(key string, fallback bool) bool {
	if p.err != nil {
		return false
	}
	raw := strings.TrimSpace(os.Getenv(key))
	if raw == "" {
		return fallback
	}
	v, err := strconv.ParseBool(raw)
	if err != nil {
		p.err = fmt.Errorf("%s must be a boolean: %w", key, err)
		return false
	}
	return v
}

func (p *envParser) duration(key string, fallback time.Duration) time.Duration {
	if p.err != nil {
		return 0
	}
	raw := strings.TrimSpace(os.Getenv(key))
	if raw == "" {
		return fallback
	}
	d, err := parseFlexibleDuration(raw)
	if err != nil || d <= 0 {
		p.err = fmt.Errorf("%s must be a positive duration (e.g. 10s, 15m, 7d), got %q", key, raw)
		return 0
	}
	return d
}

func (p *envParser) port(key, fallback string) string {
	if p.err != nil {
		return ""
	}
	v := p.str(key, fallback)
	portNum, err := strconv.Atoi(v)
	if err != nil || portNum < 1 || portNum > 65535 {
		p.err = fmt.Errorf("%s must be a valid TCP port (1-65535), got %q", key, v)
		return ""
	}
	return v
}

func (p *envParser) logLevel(key, fallback string) slog.Level {
	if p.err != nil {
		return 0
	}
	raw := p.str(key, fallback)
	switch strings.ToLower(raw) {
	case "debug":
		return slog.LevelDebug
	case "info", "":
		return slog.LevelInfo
	case "warn", "warning":
		return slog.LevelWarn
	case "error":
		return slog.LevelError
	default:
		p.err = fmt.Errorf("%s must be one of debug, info, warn, error; got %q", key, raw)
		return 0
	}
}

func (p *envParser) nonBlank(key, fallback string) string {
	if p.err != nil {
		return ""
	}
	raw := os.Getenv(key)
	if raw == "" {
		return fallback
	}
	trimmed := strings.TrimSpace(raw)
	if trimmed == "" {
		p.err = fmt.Errorf("%s must not be blank", key)
		return ""
	}
	return trimmed
}

func (p *envParser) oneOf(key, fallback string, upper bool, allowed ...string) string {
	if p.err != nil {
		return ""
	}
	v := p.str(key, fallback)
	if upper {
		v = strings.ToUpper(v)
	} else {
		v = strings.ToLower(v)
	}
	for _, option := range allowed {
		if v == option {
			return v
		}
	}
	p.err = fmt.Errorf("%s must be one of %s; got %q", key, strings.Join(allowed, ", "), v)
	return ""
}

func (p *envParser) secret(key string, isProd bool) string {
	if p.err != nil {
		return ""
	}
	v := p.str(key, "")
	if !isProd || v == "" {
		return v
	}
	if strings.HasPrefix(strings.ToLower(v), "ganti_dengan_") || len(v) < 32 {
		p.err = fmt.Errorf("%s must be at least 32 characters and not a placeholder in production", key)
		return ""
	}
	return v
}

func parseFlexibleDuration(raw string) (time.Duration, error) {
	if strings.HasSuffix(strings.ToLower(raw), "d") {
		numPart := strings.TrimSpace(raw[:len(raw)-1])
		days, err := strconv.Atoi(numPart)
		if err != nil {
			return 0, err
		}
		return time.Duration(days) * 24 * time.Hour, nil
	}
	return time.ParseDuration(raw)
}

func splitCSV(raw string) []string {
	parts := strings.Split(raw, ",")
	out := make([]string, 0, len(parts))
	for _, p := range parts {
		if trimmed := strings.TrimSpace(p); trimmed != "" {
			out = append(out, trimmed)
		}
	}
	return out
}

// loadDotEnv parses KEY=VALUE lines from path without overwriting existing env vars.
func loadDotEnv(path string) error {
	f, err := os.Open(path)
	if err != nil {
		if os.IsNotExist(err) {
			return nil
		}
		return err
	}
	defer f.Close()

	sc := bufio.NewScanner(f)
	sc.Buffer(make([]byte, 64*1024), 64*1024)
	for sc.Scan() {
		line := strings.TrimSpace(sc.Text())
		if line == "" || strings.HasPrefix(line, "#") {
			continue
		}
		k, v, ok := strings.Cut(line, "=")
		if !ok {
			continue
		}
		k = strings.TrimSpace(k)
		if k == "" {
			continue
		}
		v = strings.Trim(strings.TrimSpace(v), `"'`)
		if _, exists := os.LookupEnv(k); !exists {
			if err := os.Setenv(k, v); err != nil {
				return err
			}
		}
	}
	return sc.Err()
}
