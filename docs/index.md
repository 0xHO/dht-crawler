# DHTCrawler

**A self-hosted BitTorrent DHT crawler with a local HTTP server and MySQL 8 storage.**

This fork ships the crawler only: the DHT protocol implementation, its metadata
enrichment, and the MySQL-backed persistence layer. Content classification, the
GraphQL API, the Angular web UI, the Torznab feed and the queue workers are
**not** built here.

> **Important**
>
> This software is currently in alpha. It is ready to preview some interesting and unique features, but there will likely be bugs, as well as API and database schema changes before the (currently theoretical) 1.0 release. If you'd like to support this project and help it gain momentum, please **[give it a star on GitHub](https://github.com/0xHO/dht-crawler)**.

## DHT what now...?

The DHT crawler is **DHTCrawler**'s killer feature that makes it unique. So what is it?

You might be aware that you can enable DHT in your BitTorrent client, and that this allows you find peers who are announcing a torrent's hash to a Distributed Hash Table (DHT), rather than to a centralized tracker. DHT's lesser known feature is that it allows you to crawl the info hashes it knows about. This is how **DHTCrawler**'s DHT crawler works - it crawls the DHT network, requesting metadata about each info hash it discovers. The discovered metadata is then persisted to MySQL, where the InnoDB FULLTEXT index makes it searchable.

This means that **DHTCrawler** is not reliant on any external trackers or torrent indexers. It's a self-contained, self-hosted DHT crawler, connected via DHT to a global network of peers and constantly discovering new content.

## Features & Roadmap

### Currently implemented features

- [x] A DHT crawler and protocol implementation
- [x] MySQL 8 persistence with an InnoDB FULLTEXT search index over the crawled torrent metadata
- [x] A local HTTP server exposing crawler status, Prometheus metrics and debug endpoints
- [x] A torrent search layer over the crawled metadata (InnoDB FULLTEXT index and query compiler; no public query API yet)

### High priority features not yet implemented

- [ ] A query API for searching the indexed metadata (the HTTP server currently exposes only `/status`, `/metrics` and `/debug/pprof`)
- [ ] Authentication, API keys, access levels etc.
- [ ] Saved searches for content of particular interest

### Pipe dream features

This is where things start to get a bit nebulous. For now all focus is on delivering the core features above, but some of these ideas could be explored in future:

- [ ] In-place seeding: identify files on your computer that are part of an indexed torrent, and allow them to be seeded in place after having moved, renamed or deleted parts of the torrent
- [ ] Integration with popular BitTorrent clients
- [ ] Federation of some sort: allow friends to connect instances and pool the indexing effort, perhaps involving crowd sourcing manual content curation
- [ ] Something that looks like a decentralized private tracker; by this I probably mean something that's based partly on personal trust and manually weeding out any bad actors; I'd be wary of creating something that looks a bit like [Tribler](https://github.com/Tribler/tribler), which while an interesting project seems to have demonstrated that implementing trust, reputation and privacy at the protocol level carries too much overhead to be a compelling alternative to plain old BitTorrent, for all its imperfections
- [ ] Support for the [BitTorrent v2 protocol](https://blog.libtorrent.org/2020/09/bittorrent-v2/): It remains to be seen if wider adoption will ever make this a valuable feature
