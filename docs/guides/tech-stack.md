# The Tech Stack

> **Note**
>
> Are you an experienced developer with knowledge of GoLang, MySQL and/or BitTorrent protocols? This project is maintained as a focused fork of the upstream BitTorrent indexer, trimmed down to the crawler. If you're interested in contributing please [review the open issues](https://github.com/0xHO/dht-crawler/issues) and feel free to open a PR!

## MySQL

MySQL 8 is the primary data store, and powers the crawler storage and the InnoDB full-text search index. These make use of several MySQL-specific features, such as InnoDB full-text indexes and boolean-mode `MATCH`/`AGAINST` queries; as such, supporting other storage engines is likely to be complicated and is not a priority at the moment.

## GoLang Backend

Some key libraries used include:

- [anacrolix/torrent](https://github.com/anacrolix/torrent) not heavily used right now, but contains many useful BitTorrent utilities and could drive future features such as in-place seeding
- [fx](https://uber-go.github.io/fx/) for dependency injection and management of the application lifecycle
- [gin](https://gin-gonic.com/) for the HTTP server
- [goose](https://pressly.github.io/goose/) for database migrations
- [gorm](https://gorm.io/) for database access
- [zap](https://github.com/uber-go/zap) for logging

## Nix dev shell

The repository includes a Nix shell for a reproducible development environment. To use the shell, simply [install Nix](https://nixos.org/download/) then run `nix develop` (or better still, use [nix-direnv](https://github.com/nix-community/nix-direnv) to use the included shell automatically.

## Other tooling

- The repository includes a [Taskfile](https://taskfile.dev/) containing several useful development scripts
- GitHub actions are used for CI and for building/publishing the Docker image (the documentation is plain Markdown, with no site build)

## Architecture & Lifecycle of the DHT Crawler

The DHT and BitTorrent protocols are (rather impenetrably) documented at [bittorrent.org](http://bittorrent.org/beps/bep_0000.html). Relevant resources include:

- [BEP 5: DHT Protocol](http://bittorrent.org/beps/bep_0005.html)
- [BEP 51: Infohash Indexing](https://www.bittorrent.org/beps/bep_0051.html)
- [BEP 33: DHT Scrapes](https://www.bittorrent.org/beps/bep_0033.html)
- [BEP 10: Extension Protocol](https://www.bittorrent.org/beps/bep_0010.html)
- [The Kademlia paper](https://pdos.csail.mit.edu/~petar/papers/maymounkov-kademlia-lncs.pdf)

The rest of what I've figured out about how to implement a DHT crawler was cobbled together from [the now archived **magnetico** project](https://github.com/boramalper/magnetico) and [anacrolix's BitTorrent libraries](https://github.com/anacrolix).
