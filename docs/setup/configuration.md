# Configuration

**DHTCrawler** exposes quite a few configuration options. You shouldn't have to worry about most of them, but they are available for tinkering. If you're using the [example docker-compose file](installation.md#docker) then things _should_ "just work". I'll only cover some of the more important options here:

- `mysql.host`, `mysql.port`, `mysql.name`, `mysql.user`, `mysql.password` (default: `localhost`, `3306`, `dhtcrawler`, `root`, _empty_): Set these values to configure connection to your MySQL database.
- `mysql.dsn`: Alternatively a MySQL Data Source Name (DSN) can be specified, in the form `user:password@tcp(host:port)/database?params`. If specified, all other `mysql.*` options are ignored.
- `mysql.tls_mode` (default: `disabled`): Controls TLS for the MySQL connection: `disabled`, `preferred`, `required`, `verify-ca` or `verify-identity`.
- `mysql.connection_timeout` (default: `0`, meaning no timeout): Connection timeout in seconds. The value is a plain number, e.g. `10` becomes `timeout=10s` in the DSN.
- `dht_crawler.save_files_threshold` (default: `100`): Some torrents contain many thousands of files, which impacts performance and uses a lot of database disk space. This parameter sets a maximum limit for the number of files saved by the crawler with each torrent.
- `dht_crawler.save_pieces` (default: `false`): If true, the DHT crawler will save the pieces bytes from the torrent metadata. The pieces take up quite a lot of space, and aren't currently very useful, but they may be used by future features.
- `log.level` (default: `info`): If you're developing or just curious then you may want to set this to `debug`; note that `debug` output will be very verbose.
- `log.development` (default: `false`): If you're developing you may want to enable this flag to enable more verbose output such as stack traces.
- `log.json` (default: `false`): By default logs are output in a pretty format with colors; enable this flag if you'd prefer plain JSON.
- `log.file_rotator.enabled` (default: `false`): If true, logs will be output to rotating log files at level `log.file_rotator.level` in the `log.file_rotator.path` directory, allowing forwarding to a logs aggregator.
- `http_server.options` (default `["*"]`): A list of enabled HTTP server components. By default all are enabled. In this fork the available components are `health` (the `/status` endpoint), `prometheus` (`/metrics`), `pprof` (`/debug/pprof/*`) and `cors`.
- `http_server.local_address` (default: `:3333`): Address the HTTP server listens on.
- `dht_server.port` (default: `3334`): UDP port used by the DHT node. It is separate from the HTTP port; publish/forward it if you want inbound DHT peers.
- `dht_crawler.scaling_factor` (default: `10`): There are various rate and concurrency limits associated with the DHT crawler. This parameter is a rough proxy for resource usage of the crawler; concurrency and buffer size of the various pipeline channels are multiplied by this value. Diminishing returns may result from exceeding the default value of 10. Since the software has not been tested on a wide variety of hardware and network conditions your mileage may vary here...

The complete list of options is defined by the config structs next to their components (for example `internal/dhtcrawler/config.go`, `internal/httpserver/config.go`, `internal/database/mysql/config.go`, `internal/protocol/dht/server/config.go` and `internal/logging/config.go`); `internal/config` only holds the framework that resolves the values. This fork has no CLI, so options are read from `config.yml` and environment variables at startup.

## Specifying configuration values

Configuration paths are delimited by dots. If you're specifying configuration in a YAML file then each dot represents a nesting level, for example to configure `log.json` and `http_server.cors.allowed_origins`:

```yaml
log:
  json: true
http_server:
  cors:
    allowed_origins:
      - https://example1.com
      - https://example2.com
```

> **Note**
>
> This is not a suggested configuration file, it's just an example of how to specify configuration values.

To configure these same values with environment variables, upper-case the path and replace all dots with underscores, for example:

```sh
LOG_JSON=true \
HTTP_SERVER_CORS_ALLOWED_ORIGINS=https://example1.com,https://example2.com \
  ./dhtcrawler
```

## Configuration precedence

In order of precedence, configuration values will be read from:

- Environment variables
- The comma-separated list of config file paths specified in the `EXTRA_CONFIG_FILES` environment variable
- `config.yml` in the current working directory
- `config.yml` in the [XDG-compliant](https://specifications.freedesktop.org/basedir-spec/basedir-spec-latest.html) config location for the current user (for example on MacOS this is `~/Library/Application Support/dhtcrawler/config.yml`)
- Default values

> **Warning**
>
> Environment variables can be used to configure simple scalar types (strings, numbers, booleans) and slice types (arrays). For more complex configuration types such as maps you'll have to use YAML configuration. **DHTCrawler** will exit with an error if it's unable to parse a provided configuration value.

## VPN configuration

It's recommended that you run **DHTCrawler** behind a VPN. If you're using Docker then [gluetun](https://github.com/qdm12/gluetun-wiki) is a good solution for this, although the networking settings can be tricky. The repository's `docker-compose.yml` does not include a VPN service, so you would need to add one yourself (and route the crawler container through it).

