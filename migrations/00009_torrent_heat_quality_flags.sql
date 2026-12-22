-- +goose Up
-- +goose NO TRANSACTION

-- Torrent level heat and quality flags.
--
-- The design plan (bt-search-site-design-plan.md) lists two more fields on the
-- torrent entity:
--
--   heat          – M1, internal popularity metric.  It drives the /hot
--                   listing; the formula is never published.  The plan
--                   suggests "discovery count + internal views, over a recent
--                   window"; the crawler only knows the DHT side, so heat is
--                   computed from the discovery count and the recency of the
--                   last sighting.  The site can refine it later without a
--                   schema change (the column is overwritten in place).
--
--   quality_flags – M1, optional neutral badges on the detail page and the
--                   file table, for example "large manifest" or "many
--                   mixed files".  Stored as a JSON array of short strings so
--                   the site renders them without a lookup table.
--
-- Both are materialised columns: they are read on every listing page and
-- deriving them per request would mean a scan over ~3M rows.

-- ============================================================================
-- Part 1. torrents.heat
-- ============================================================================

-- +goose StatementBegin
alter table `torrents`
  add column `heat` int unsigned not null default 0 comment '内部热度：热门列表排序口径（不对外公开）' after `category`;

-- +goose StatementEnd

-- +goose StatementBegin
alter table `torrents` add key `idx_torrents_heat` (`heat`);

-- +goose StatementEnd

-- ============================================================================
-- Part 2. torrents.quality_flags
-- ============================================================================

-- +goose StatementBegin
alter table `torrents`
  add column `quality_flags` json null comment '质量提示标记数组（JSON string array），如 large-manifest / mixed-files' after `heat`;

-- +goose StatementEnd

-- +goose Down
-- +goose NO TRANSACTION

-- +goose StatementBegin
alter table `torrents` drop key `idx_torrents_heat`;

-- +goose StatementEnd

-- +goose StatementBegin
alter table `torrents` drop column `quality_flags`;

-- +goose StatementEnd

-- +goose StatementBegin
alter table `torrents` drop column `heat`;

-- +goose StatementEnd
