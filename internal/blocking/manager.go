package blocking

import (
	"bytes"
	"context"
	"database/sql"
	"errors"
	"fmt"
	"maps"
	"slices"
	"strings"
	"sync"
	"time"

	"github.com/0xHO/dhtcrawler/internal/bloom"
	"github.com/0xHO/dhtcrawler/internal/protocol"
)

type Manager interface {
	Filter(ctx context.Context, hashes []protocol.ID) ([]protocol.ID, error)
	Block(ctx context.Context, hashes []protocol.ID, flush bool) error
	Flush(ctx context.Context) error
}

type manager struct {
	mutex         sync.Mutex
	db            *sql.DB
	buffer        map[protocol.ID]struct{}
	filter        *bloom.StableBloomFilter
	maxBufferSize int
	lastFlushedAt time.Time
	maxFlushWait  time.Duration
}

func (m *manager) Filter(ctx context.Context, hashes []protocol.ID) ([]protocol.ID, error) {
	m.mutex.Lock()
	defer m.mutex.Unlock()

	if m.filter == nil || m.shouldFlush() {
		if flushErr := m.flush(ctx); flushErr != nil {
			return nil, flushErr
		}
	}

	filtered := make([]protocol.ID, 0, len(hashes))

	for _, hash := range hashes {
		if _, ok := m.buffer[hash]; ok {
			continue
		}

		if m.filter.Test(hash[:]) {
			continue
		}

		filtered = append(filtered, hash)
	}

	return filtered, nil
}

func (m *manager) Block(ctx context.Context, hashes []protocol.ID, flush bool) error {
	m.mutex.Lock()
	defer m.mutex.Unlock()

	for _, hash := range hashes {
		m.buffer[hash] = struct{}{}
	}

	if flush || m.shouldFlush() {
		if flushErr := m.flush(ctx); flushErr != nil {
			return flushErr
		}
	}

	return nil
}

func (m *manager) Flush(ctx context.Context) error {
	m.mutex.Lock()
	defer m.mutex.Unlock()

	if len(m.buffer) == 0 {
		return nil
	}

	return m.flush(ctx)
}

const blockedTorrentsBloomFilterKey = "blocked_torrents"

// deleteTorrents deletes the given info hashes using a parameterised IN list.
// MySQL has no equivalent of PostgreSQL's `= any($1)` array containment operator, so the
// placeholders are built explicitly.
func deleteTorrents(ctx context.Context, tx *sql.Tx, hashes []protocol.ID) error {
	if len(hashes) == 0 {
		return nil
	}

	placeholders := strings.Repeat("?,", len(hashes))
	placeholders = strings.TrimSuffix(placeholders, ",")

	args := make([]any, len(hashes))
	for i, hash := range hashes {
		args[i] = hash[:]
	}

	_, err := tx.ExecContext(ctx, "DELETE FROM torrents WHERE info_hash IN ("+placeholders+")", args...)
	if err != nil {
		return fmt.Errorf("failed to delete from torrents table: %w", err)
	}

	return nil
}

// loadBloomFilter reads the persisted bloom filter bytes, if any.
func loadBloomFilter(ctx context.Context, tx *sql.Tx) (*bloom.StableBloomFilter, bool, error) {
	const query = "SELECT filter_payload FROM bloom_filters" +
		" WHERE filter_key = ?"

	var data []byte

	err := tx.QueryRowContext(ctx, query, blockedTorrentsBloomFilterKey).Scan(&data)
	if err != nil {
		if errors.Is(err, sql.ErrNoRows) {
			return nil, false, nil
		}

		return nil, false, fmt.Errorf("failed to get bloom filter record: %w", err)
	}

	bf := bloom.NewDefaultStableBloomFilter()

	if len(data) > 0 {
		if _, err := bf.ReadFrom(bytes.NewReader(data)); err != nil {
			return nil, false, fmt.Errorf("failed to read current bloom filter: %w", err)
		}
	}

	return bf, true, nil
}

// saveBloomFilter upserts the bloom filter bytes.
func saveBloomFilter(ctx context.Context, tx *sql.Tx, bf *bloom.StableBloomFilter, now time.Time) error {
	var buf bytes.Buffer

	if _, err := bf.WriteTo(&buf); err != nil {
		return fmt.Errorf("failed to serialize bloom filter: %w", err)
	}

	_, err := tx.ExecContext(ctx,
		"INSERT INTO bloom_filters (filter_key, filter_payload, created_at, updated_at) VALUES (?, ?, ?, ?) "+
			"ON DUPLICATE KEY UPDATE filter_payload = VALUES(filter_payload), updated_at = VALUES(updated_at)",
		blockedTorrentsBloomFilterKey, buf.Bytes(), now, now)
	if err != nil {
		return fmt.Errorf("failed to save bloom filter record: %w", err)
	}

	return nil
}

func (m *manager) flush(ctx context.Context) error {
	hashes := slices.Collect(maps.Keys(m.buffer))

	tx, err := m.db.BeginTx(ctx, nil)
	if err != nil {
		return fmt.Errorf("failed to begin transaction: %w", err)
	}

	defer func() {
		_ = tx.Rollback()
	}()

	if err := deleteTorrents(ctx, tx, hashes); err != nil {
		return err
	}

	bf, found, err := loadBloomFilter(ctx, tx)
	if err != nil {
		return err
	}

	if !found {
		bf = bloom.NewDefaultStableBloomFilter()
	}

	for _, hash := range hashes {
		bf.Add(hash[:])
	}

	now := time.Now()

	if err := saveBloomFilter(ctx, tx, bf, now); err != nil {
		return err
	}

	if err := tx.Commit(); err != nil {
		return fmt.Errorf("failed to commit transaction: %w", err)
	}

	m.buffer = make(map[protocol.ID]struct{})
	m.filter = bf
	m.lastFlushedAt = now

	return nil
}

func (m *manager) shouldFlush() bool {
	return len(m.buffer) >= m.maxBufferSize || time.Since(m.lastFlushedAt) >= m.maxFlushWait
}
