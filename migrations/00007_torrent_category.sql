-- +goose Up
-- +goose NO TRANSACTION

-- Materialised category for the publish site.
--
-- The site (btih.net style tiles) renders a category badge on every card and
-- offers a /category/{type} listing.  The vocabulary is deliberately small:
--
--   Video | Audio | Document | Application | Archive | Image | Other
--
-- Why a column and not a view:
--   torrents.extension is a generated column that is only populated for
--   single-file torrents (~35% of the table).  Multi-file torrents carry the
--   file list in torrent_file_lists (packed, up to 100 entries) and the media
--   type in torrent_classifications (non_adult_type / medium).  Deriving the
--   badge at query time would mean a join plus expression work over ~3M rows
--   for every listing page, so the value is materialised here and refreshed by
--   scripts/producer/category_producer.py.
--
-- Resolution order used by the producer (first hit wins):
--   1. single-file extension (torrents.extension)
--   2. extension of the largest file of a multi-file torrent (the file list is
--      stored size-descending, so the first path is the largest file)
--   3. torrent_classifications (non_adult_type / medium)
--   4. 'Other'
--
-- The column stays nullable: rows that have not been processed yet are NULL
-- and are simply not rendered with a badge.

-- ============================================================================
-- Part 1. torrents.category
-- ============================================================================

-- +goose StatementBegin
alter table `torrents`
  add column `category` varchar(16) null comment '站点七类角标：Video/Audio/Document/Application/Archive/Image/Other' after `removed_reason`;

-- +goose StatementEnd

-- ============================================================================
-- Part 2. listing indexes
-- ============================================================================

-- +goose StatementBegin
alter table `torrents` add key `idx_torrents_category_size` (`category`, `size`);

-- +goose StatementEnd

-- +goose StatementBegin
alter table `torrents` add key `idx_torrents_category_created_at` (`category`, `created_at`);

-- +goose StatementEnd

-- +goose Down
-- +goose NO TRANSACTION

-- +goose StatementBegin
alter table `torrents` drop key `idx_torrents_category_created_at`;

-- +goose StatementEnd

-- +goose StatementBegin
alter table `torrents` drop key `idx_torrents_category_size`;

-- +goose StatementEnd

-- +goose StatementBegin
alter table `torrents` drop column `category`;

-- +goose StatementEnd
