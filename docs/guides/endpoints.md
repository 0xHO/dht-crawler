# **DHTCrawler** Endpoints

**DHTCrawler** exposes functionality on a number of endpoints. The HTTP server listens on `:3333` by default (`http_server.local_address`); the DHT node uses a separate UDP port (`dht_server.port`, default `3334`).

- `/metrics` - Prometheus metrics
- `/debug/pprof/*` - Go pprof profiling endpoints
- `/status` - Health check/status endpoint (HTTP `200` when healthy, `503` when a check fails)

There is no content query API in this fork: the endpoints above are operational/read-only, and crawled metadata is stored in MySQL for other tools to consume.
