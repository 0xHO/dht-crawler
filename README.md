# DHTCrawler

A self-hosted BitTorrent DHT crawler with a local HTTP server and MySQL 8 storage. This fork keeps only the crawler slice of bitmagnet: the content classifier, GraphQL API, web UI, torznab feed and queue workers of the original project are not built here. The HTTP server exposes operational endpoints only (`/status`, `/metrics`, `/debug/pprof/*`); there is no content query API yet.

Docs: [docs/](docs/) in this repository. The upstream project is documented at [bitmagnet.io](https://bitmagnet.io).

## Fork notice

This is an independently maintained fork of
[bitmagnet/bitmagnet](https://github.com/bitmagnet/bitmagnet), based on upstream
commit `e31b30d`. It diverges in two ways: storage is MySQL 8 instead of
PostgreSQL, and the product surface is trimmed to the DHT crawler plus HTTP
server. Changes are not merged back upstream; upstream updates are cherry-picked
manually when needed. Fork versions follow the upstream `v0.10.x` line; notable
fork changes are listed in [CHANGELOG.md](CHANGELOG.md). 本 fork 独立维护、不再向
上游合并，升级按上游版本线对照功能选择性摘取。

## Naming and licence

The fork was named bitmagnet until 2026-12-11, when the crawler-only surface
was renamed to DHTCrawler. [LICENSE](LICENSE) keeps
`Copyright (c) 2023 bitmagnet contributors` verbatim and first, with
`Copyright (c) 2026 0xHO` appended below it; the MIT terms are unchanged.
Upstream attribution stays in code comments where it explains provenance. The
DHT node-ID suffix and peer-ID prefix now use `-DC0001-` (upstream used
`-BM0001-`); this changes only newly generated ids, and rows written before the
rename remain readable.
