# Installation

## Docker

The quickest way to get up-and-running with **DHTCrawler** is with [Docker Compose](https://docs.docker.com/compose/). The following `docker-compose.yml` is a minimal example; the [docker compose configuration in the GitHub repository](https://github.com/0xHO/dht-crawler/blob/main/docker-compose.yml) is the current crawler + MySQL stack (it contains no VPN or observability services).

```yml
# Crawler-only deployment: DHT crawler + HTTP server + MySQL.
# Build locally: docker compose build && docker compose up -d

services:
  dht-crawler:
    build:
      context: .
      dockerfile: Dockerfile
    image: dht-crawler:latest
    container_name: dht-crawler
    restart: unless-stopped
    volumes:
      - ./config:/root/.config/dhtcrawler
      - ./data/dhtcrawler:/root/.local/share/dhtcrawler
    environment:
      - MYSQL_HOST=mysql
      - MYSQL_PORT=3306
      - MYSQL_USER=dhtcrawler
      - MYSQL_PASSWORD=dhtcrawler
      - MYSQL_NAME=dhtcrawler
    ports:
      # HTTP server on :3333 (TCP), serving /status (health checks),
      # /metrics (Prometheus) and /debug/pprof (profiling).
      # The DHT node uses a separate UDP port (dht_server.port, default 3334);
      # publish/forward "3334:3334/udp" if you want inbound DHT peers.
      - "3333:3333"
    depends_on:
      mysql:
        condition: service_healthy
    healthcheck:
      # /status returns 503 while the DHT crawler has no peers, so probe the
      # metrics endpoint instead: it is up as soon as the HTTP server is.
      test: ["CMD-SHELL", "curl -fsS http://127.0.0.1:3333/metrics > /dev/null"]
      interval: 30s
      start_period: 20s
      retries: 3
    networks:
      dht-crawler:
        ipv4_address: 192.168.55.10

  mysql:
    image: docker.1ms.run/library/mysql:8.0
    container_name: dht-crawler-mysql
    restart: unless-stopped
    volumes:
      - mysql-data:/var/lib/mysql
    environment:
      - MYSQL_ROOT_PASSWORD=root
      - MYSQL_DATABASE=dhtcrawler
      - MYSQL_USER=dhtcrawler
      - MYSQL_PASSWORD=dhtcrawler
    # Server options required by DHTCrawler's InnoDB FULLTEXT layer:
    # - innodb_ft_min_token_size=1 so that single-character CJK tokens are indexed
    # - innodb_ft_enable_stopword=0 so that words like "the"/"in" remain searchable
    command:
      - --character-set-server=utf8mb4
      - --collation-server=utf8mb4_unicode_ci
      - --innodb-ft-min-token-size=1
      - --innodb-ft-enable-stopword=0
      - --innodb-ft-max-token-size=84
      - --default-authentication-plugin=mysql_native_password
      # The baseline migration creates triggers; with binary logging on, MySQL
      # rejects CREATE TRIGGER for a non-SUPER user unless this is enabled.
      - --log-bin-trust-function-creators=1
    healthcheck:
      test: ["CMD-SHELL", "mysqladmin ping -h 127.0.0.1 -u root -proot"]
      interval: 10s
      start_period: 20s
      retries: 10
    networks:
      dht-crawler:
        ipv4_address: 192.168.55.11

volumes:
  mysql-data:

networks:
  dht-crawler:
    driver: bridge
    ipam:
      config:
        - subnet: 192.168.55.0/24
```

After running `docker compose up -d`, the DHT crawler and the HTTP server start automatically (this fork ships no other workers, and it has no CLI). Check `http://localhost:3333/status` for health and `http://localhost:3333/metrics` for crawler counters; torrents seen on the DHT network are written to MySQL as they arrive. The DHT node listens on UDP `3334` (`dht_server.port`); the snippet above does not publish it, so peers are reached outbound unless you add `"3334:3334/udp"` or forward that port.

To upgrade an installation that builds the image locally (as in the compose file above), run:

```sh
docker compose build --pull dht-crawler
docker compose up -d dht-crawler
```

If you prefer the prebuilt image, set the service's `image:` to `ghcr.io/0xho/dht-crawler:latest` (and remove its `build:` section), then run `docker compose pull dht-crawler && docker compose up -d dht-crawler`.
