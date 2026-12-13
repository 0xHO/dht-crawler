package app

import (
	"os"
	"time"

	"github.com/0xHO/dhtcrawler/internal/app/appfx"
	"github.com/0xHO/dhtcrawler/internal/logging/loggingfx"
	"github.com/0xHO/dhtcrawler/internal/worker"
	"go.uber.org/fx"
	"go.uber.org/zap"
)

// defaultStartTimeout bounds the whole fx start phase, which includes applying
// database migrations. DDL is not transactional, so a start timeout in the
// middle of a migration aborts it half-way (goose resumes on the next boot, but
// big tables are rebuilt more than once). Schema migrations that add comments
// to the multi-hundred-megabyte tables (torrents, torrent_file_lists,
// torrent_classifications) rebuild them and take well over ten minutes on a
// populated database, hence the generous default. Override with
// DHT_CRAWLER_START_TIMEOUT (e.g. "45m") for slower disks.
const defaultStartTimeout = 60 * time.Minute

func startTimeout() time.Duration {
	if v := os.Getenv("DHT_CRAWLER_START_TIMEOUT"); v != "" {
		if d, err := time.ParseDuration(v); err == nil && d > 0 {
			return d
		}
	}

	return defaultStartTimeout
}

// New is the crawler-only minimal entry: it starts the process directly with
// all registered workers enabled (dht_crawler + http_server). No CLI parsing.
func New() *fx.App {
	return fx.New(
		fx.StartTimeout(startTimeout()),
		appfx.New(),
		loggingfx.WithLogger(),
		fx.Invoke(func(
			lc fx.Lifecycle,
			registry worker.Registry,
			logger *zap.SugaredLogger,
		) {
			registry.EnableAll()
			logger.Debug("app invoked, all workers enabled")
			lc.Append(fx.Hook{
				OnStart: registry.Start,
				OnStop:  registry.Stop,
			})
		}),
	)
}
