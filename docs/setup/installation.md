# Installation

## Docker

The quickest way to get up-and-running with **DHTCrawler** is with [Docker Compose](https://docs.docker.com/compose/). The following `docker-compose.yml` is a minimal example. For a more full-featured example including VPN routing and observability services see the [docker compose configuration in the GitHub repository](https://github.com/0xHO/dht-crawler/blob/main/docker-compose.yml).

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
      # After the crawler-only trim there is a single HTTP server on :3333.
      # It serves /status (health checks), /metrics (Prometheus) and
      # /debug/pprof (profiling); the DHT crawler uses the same port for its
      # peer protocol.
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

After running `docker compose up -d`, the DHT crawler and the HTTP server start automatically (this fork ships no other workers, and it has no CLI). Check `http://localhost:3333/status` for health and `http://localhost:3333/metrics` for crawler counters; torrents seen on the DHT network are written to MySQL as they arrive.

To upgrade your installation you can run:

```sh
docker compose down dht-crawler
docker pull ghcr.io/0xHO/dht-crawler:latest
docker compose up -d dht-crawler
```

