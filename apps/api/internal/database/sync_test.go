package database

import (
	"context"
	"errors"
	"io"
	"log/slog"
	"sync"
	"testing"
	"time"
)

type fakeSyncer struct {
	hasSync bool

	mu        sync.Mutex
	pullCalls int
	pushCalls int
	pullErr   error
	pushErrs  []error
}

func (f *fakeSyncer) HasSync() bool { return f.hasSync }

func (f *fakeSyncer) Pull(context.Context) (bool, error) {
	f.mu.Lock()
	defer f.mu.Unlock()
	f.pullCalls++
	if f.pullErr != nil {
		return false, f.pullErr
	}
	return true, nil
}

func (f *fakeSyncer) Push(context.Context) error {
	f.mu.Lock()
	defer f.mu.Unlock()
	f.pushCalls++
	if len(f.pushErrs) > 0 {
		err := f.pushErrs[0]
		f.pushErrs = f.pushErrs[1:]
		return err
	}
	return nil
}

func (f *fakeSyncer) counts() (pulls, pushes int) {
	f.mu.Lock()
	defer f.mu.Unlock()
	return f.pullCalls, f.pushCalls
}

func discardSyncLogger() *slog.Logger {
	return slog.New(slog.NewTextHandler(io.Discard, nil))
}

func TestAutoSyncerNilWhenInactive(t *testing.T) {
	if s := NewAutoSyncer(nil, discardSyncLogger(), AutoSyncConfig{}); s != nil {
		t.Fatal("expected nil AutoSyncer for nil Syncer")
	}
	if s := NewAutoSyncer(&fakeSyncer{hasSync: false}, discardSyncLogger(), AutoSyncConfig{}); s != nil {
		t.Fatal("expected nil AutoSyncer when HasSync is false")
	}
}

func TestAutoSyncerPushRebasesOnConflict(t *testing.T) {
	fs := &fakeSyncer{
		hasSync:  true,
		pushErrs: []error{errors.New("remote ahead"), nil},
	}
	as := NewAutoSyncer(fs, discardSyncLogger(), AutoSyncConfig{
		Timeout:     2 * time.Second,
		PushOnWrite: true,
	})

	if err := as.Push(context.Background()); err != nil {
		t.Fatalf("Push() error: %v", err)
	}
	pulls, pushes := fs.counts()
	if pulls != 1 || pushes != 2 {
		t.Fatalf("counts = (pulls=%d, pushes=%d), want (1, 2)", pulls, pushes)
	}
}

func TestAutoSyncerStartStopPeriodicAndFlush(t *testing.T) {
	fs := &fakeSyncer{hasSync: true}
	as := NewAutoSyncer(fs, discardSyncLogger(), AutoSyncConfig{
		Interval:    15 * time.Millisecond,
		Timeout:     2 * time.Second,
		PushOnWrite: true,
	})

	as.Start()
	deadline := time.Now().Add(500 * time.Millisecond)
	for time.Now().Before(deadline) {
		pulls, pushes := fs.counts()
		if pulls >= 1 && pushes >= 1 {
			break
		}
		time.Sleep(10 * time.Millisecond)
	}

	if err := as.Stop(context.Background()); err != nil {
		t.Fatalf("Stop() error: %v", err)
	}
	pulls, pushes := fs.counts()
	if pulls < 1 || pushes < 2 {
		t.Fatalf("expected >=1 periodic pull and >=2 pushes including shutdown flush, got (pulls=%d, pushes=%d)", pulls, pushes)
	}
}
