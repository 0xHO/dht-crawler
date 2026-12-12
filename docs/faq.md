# Frequently Asked Questions

## Does **DHTCrawler** download or distribute any illegal or copyright-infringing content?

No. **DHTCrawler** does not download, store or distribute any content _at all_. It only downloads **metadata about** content. It may download **metadata about** illegal or copyright infringing content, and users should therefore exercise discretion in any magnet links they add to their BitTorrent client. This fork contains no content classifier, so no metadata is filtered out automatically; if that matters to you, treat the index accordingly.

## Should I use a VPN with **DHTCrawler**?

It is recommended to use a VPN: **DHTCrawler** may download **metadata about** illegal and copyrighted content. It is possible that rudimentary law enforcement and anti-piracy tracking tools would incorrectly flag this activity, although we've never heard about anyone getting into trouble for using this or similar metadata crawlers. Setting up a VPN is simple and cheap, and it's better to be safe than sorry. We are not affiliated with any VPN providers, but if you're unsure which provider to choose, we can recommend [Mullvad](https://mullvad.net/) and [ProtonVPN](https://protonvpn.com/).

## Is **DHTCrawler** intended to be used as a public service?

No, it was designed to be self-hosted. It exposes only read-only operational endpoints (`/status`, `/metrics`, `/debug/pprof`), and no security or scalability review has taken place, so it's not advised. This fork exposes no content query API, so there is nothing here intended to back a public service.

## What are the system requirements for **DHTCrawler**?

As a rough guide, you should allow around 300MB RAM for DHTCrawler, and at least 1GB RAM for the MySQL database. You should allow roughly 80GB of disk space per 10 million torrents, which should suffice for several months of crawling, however there is no upper limit to how many torrents might ultimately be crawled. The database will run fastest when it has plenty of RAM and a fast disk, preferably a SSD.

## I've started **DHTCrawler** for the first time and am not seeing torrents right away, is something wrong?

If everything is working, **DHTCrawler** will begin persisting torrents to the MySQL database within minutes of startup. There is no web UI in this fork, so check the crawler directly: `curl localhost:3333/status` returns `200` while the crawler is healthy and `503` otherwise, the container logs show crawl activity, and the metrics endpoint at `/metrics` exposes the `dhtcrawler_dht_crawler_persisted_total` counter. Check the next question if you're still not seeing torrents.

## **DHTCrawler** isn't finding any new torrents, what's wrong?

> **Important**
>
> **DHTCrawler** is known to work well on Linux and MacOS; if it isn't finding new torrents when running on these platforms, this is probably due to a misconfiguration, rather than a bug in the software.
>
> Note that some Windows users have reported issues: if you are having issues on Windows, then for now it's advisable to run the software on Linux or MacOS instead.

**DHTCrawler** reports health on the `/status` endpoint: it returns `200` while all workers are running and healthy, and `503` otherwise. Check it with `curl localhost:3333/status`.

The most common issues are networking, firewall or a VPN misconfigurations preventing **DHTCrawler** from connecting to the DHT.

The container logs and the metrics endpoint are the tools for diagnosing a stalled crawl. The following would indicate a problem:

- `dhtcrawler_dht_crawler_persisted_total` not increasing over time
- Repeated errors in the container logs while connecting to DHT peers
- `/status` returning `503` instead of `200`

## At what rate will **DHTCrawler** crawl torrents from the DHT?

This will depend on a number of factors, including your hardware and network conditions, and your [`dht_crawler.scaling_factor` configuration](setup/configuration.md). Typically it can be anything from 100 to 1,000 torrents per minute. Crawling is likely to slow down as your index grows larger, as it's more likely that any discovered torrent will already be in your index.

## How can I see exactly how many torrents **DHTCrawler** has crawled in the current session?

Check the `dht-crawler` container logs, or visit the metrics endpoint at `/metrics` and check the metric `dhtcrawler_dht_crawler_persisted_total`. `{entity="Torrent"}` corresponds to newly crawled torrents, and `{entity="TorrentsTorrentSource"}` corresponds to torrents that were rediscovered and had their seeders/leechers count, and last-seen-on date updated.

## How are the seeders/leechers numbers determined for torrents crawled from the DHT?

The DHT crawler uses a [BEP33 scrape request](https://www.bittorrent.org/beps/bep_0033.html) to provide a very rough estimate of the current seeders/leechers.

## How do I know if a torrent crawled by **DHTCrawler** is being actively seeded, and that I'll be able to download it?

The short answer is you can't. The only way to know for sure is to add an info hash to your BitTorrent client. The seeders/leechers count provides an imperfect indicator of the torrent's health. In future **DHTCrawler** may provide "decentralized tracker"-like features that would improve this.

## Can I ask **DHTCrawler**'s DHT crawler to crawl specific hashes?

No. The DHT crawler works by sampling random info hashes from the network, and was not designed to locate specific hashes - it only crawls what it finds by chance. This fork has no import endpoint: only what the crawler finds by chance is indexed.

## Can I run multiple **DHTCrawler** instances pointing to the same database?

Yes you can, just point multiple instances to one database and it will work - _but_ it will put more load on the database and cause the app to run slower. An alternative is to run multiple instances with multiple databases, and periodically [merge the databases](guides/backup-restore-merge.md).
