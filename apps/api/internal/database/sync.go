package database

import (
	"context"
	"log/slog"
	"sync"
	"time"
)

const defaultAutoSyncTimeout = 10 * time.Second

// AutoSyncConfig configures automatic Pull/Push synchronization with Turso Cloud.
type AutoSyncConfig struct {
	Interval    time.Duration
	Timeout     time.Duration
	PushOnWrite bool
}

// AutoSyncer coordinates startup, per-write, periodic, and shutdown Turso Cloud sync.
type AutoSyncer struct {
	syncer      Syncer
	logger      *slog.Logger
	interval    time.Duration
	timeout     time.Duration
	pushOnWrite bool

	opMu    sync.Mutex
	stateMu sync.Mutex
	cancel  context.CancelFunc
	wg      sync.WaitGroup
	started bool
	stopped bool
}

// NewAutoSyncer builds an AutoSyncer around syncer when remote sync is active.
// Returns nil if syncer is nil or does not have active remote sync.
func NewAutoSyncer(syncer Syncer, logger *slog.Logger, cfg AutoSyncConfig) *AutoSyncer {
	if syncer == nil || !syncer.HasSync() {
		return nil
	}
	if logger == nil {
		logger = slog.Default()
	}
	timeout := cfg.Timeout
	if timeout <= 0 {
		timeout = defaultAutoSyncTimeout
	}
	interval := cfg.Interval
	if interval < 0 {
		interval = 0
	}
	return &AutoSyncer{
		syncer:      syncer,
		logger:      logger,
		interval:    interval,
		timeout:     timeout,
		pushOnWrite: cfg.PushOnWrite,
	}
}

// PushOnWriteEnabled reports whether HTTP write requests should trigger an immediate Push.
func (s *AutoSyncer) PushOnWriteEnabled() bool {
	return s != nil && s.pushOnWrite
}

// Pull fetches remote changes and rebases local unpushed commits on top.
func (s *AutoSyncer) Pull(ctx context.Context) (bool, error) {
	if s == nil {
		return false, nil
	}
	s.opMu.Lock()
	defer s.opMu.Unlock()

	syncCtx, cancel := s.withTimeout(ctx)
	defer cancel()
	return s.syncer.Pull(syncCtx)
}

// Push uploads local changes to Turso Cloud, pulling and retrying once if remote advanced.
func (s *AutoSyncer) Push(ctx context.Context) error {
	if s == nil {
		return nil
	}
	s.opMu.Lock()
	defer s.opMu.Unlock()

	syncCtx, cancel := s.withTimeout(ctx)
	defer cancel()

	if err := s.syncer.Push(syncCtx); err != nil {
		if syncCtx.Err() == nil {
			if _, pullErr := s.syncer.Pull(syncCtx); pullErr == nil {
				if retryErr := s.syncer.Push(syncCtx); retryErr == nil {
					return nil
				} else {
					return retryErr
				}
			}
		}
		return err
	}
	return nil
}

// SyncCycle pulls remote changes and then pushes any pending local changes.
func (s *AutoSyncer) SyncCycle(ctx context.Context) error {
	if s == nil {
		return nil
	}
	s.opMu.Lock()
	defer s.opMu.Unlock()

	syncCtx, cancel := s.withTimeout(ctx)
	defer cancel()

	pulled, err := s.syncer.Pull(syncCtx)
	if err != nil {
		return err
	}
	if pulled {
		s.logger.DebugContext(syncCtx, "pulled updates from turso cloud")
	}
	return s.syncer.Push(syncCtx)
}

// Start launches the periodic background sync worker if Interval is positive.
func (s *AutoSyncer) Start() {
	if s == nil || s.interval <= 0 {
		return
	}
	s.stateMu.Lock()
	if s.started || s.stopped {
		s.stateMu.Unlock()
		return
	}
	loopCtx, cancel := context.WithCancel(context.Background())
	s.cancel = cancel
	s.started = true
	s.wg.Add(1)
	s.stateMu.Unlock()

	go s.runLoop(loopCtx)
}

// Stop halts the periodic background worker and flushes local changes with a final Push.
func (s *AutoSyncer) Stop(ctx context.Context) error {
	if s == nil {
		return nil
	}
	s.stateMu.Lock()
	s.stopped = true
	cancel := s.cancel
	s.cancel = nil
	s.stateMu.Unlock()

	if cancel != nil {
		cancel()
	}
	s.wg.Wait()

	return s.Push(ctx)
}

func (s *AutoSyncer) runLoop(ctx context.Context) {
	defer s.wg.Done()

	ticker := time.NewTicker(s.interval)
	defer ticker.Stop()

	for {
		select {
		case <-ctx.Done():
			return
		case <-ticker.C:
			if err := s.SyncCycle(ctx); err != nil && ctx.Err() == nil {
				s.logger.Warn("periodic turso cloud sync failed", "error", err)
			}
		}
	}
}

func (s *AutoSyncer) withTimeout(ctx context.Context) (context.Context, context.CancelFunc) {
	if ctx == nil {
		ctx = context.Background()
	}
	if s.timeout <= 0 {
		return ctx, func() {}
	}
	return context.WithTimeout(ctx, s.timeout)
}
