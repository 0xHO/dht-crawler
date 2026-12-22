-- +goose Up
-- +goose NO TRANSACTION

-- Merge the per-source listing table into `torrents`.
--
-- `torrents_torrent_sources` is the upstream multi-source join table.  This
-- fork has exactly one source ('dht') and the relation is 1:1 with
-- `torrents`, so keeping a second table doubles the row count of the largest
-- pair of tables and forces a join on the hot triage path.
--
-- This migration only *adds* the columns and copies the data.  The old table
-- is dropped by a later migration, after the new binary is deployed, because
-- the running crawler still writes to it.
--
-- Column mapping (source row -> torrents column):
--   seeders            -> seeders
--   leechers           -> leechers
--   published_at       -> published_at
--   observation_count  -> observation_count
--   last_seen_at       -> last_seen_at (GREATEST of both, both mean
--                         "last time this torrent was observed")
--   import_id          -> dropped (always NULL: no importer in this fork)
--   source             -> dropped (always 'dht')
--   created_at/updated_at of the source row -> dropped (the torrent row has
--                         its own timestamps)

-- ============================================================================
-- Part 1. new columns on torrents
-- ============================================================================

-- +goose StatementBegin
alter table `torrents`
  add column `seeders` int null comment '来源报告的做种数' after `quality_flags`,
  add column `leechers` int null comment '来源报告的下载数' after `seeders`,
  add column `published_at` datetime(6) null comment '来源侧发布时间' after `leechers`,
  add column `observation_count` int unsigned not null default 0 comment '该种子的观测次数' after `published_at`;

-- +goose StatementEnd

-- ============================================================================
-- Part 2. copy the source rows
-- ============================================================================

-- +goose StatementBegin
update `torrents` t
  join `torrents_torrent_sources` s on s.info_hash = t.info_hash
   set t.seeders           = s.seeders,
       t.leechers          = s.leechers,
       t.published_at      = s.published_at,
       t.observation_count = s.observation_count,
       t.last_seen_at      = greatest(coalesce(t.last_seen_at, s.last_seen_at), coalesce(s.last_seen_at, t.last_seen_at))
 where t.seeders is null;
-- +goose StatementEnd

-- ============================================================================
-- Part 3. ranking index (the old table had one on (source, seeders))
-- ============================================================================

-- +goose StatementBegin
alter table `torrents` add key `idx_torrents_seeders` (`seeders`);

-- +goose StatementEnd

-- +goose Down
-- +goose NO TRANSACTION

-- +goose StatementBegin
alter table `torrents` drop key `idx_torrents_seeders`;

-- +goose StatementEnd

-- +goose StatementBegin
alter table `torrents`
  drop column `seeders`,
  drop column `leechers`,
  drop column `published_at`,
  drop column `observation_count`;

-- +goose StatementEnd
