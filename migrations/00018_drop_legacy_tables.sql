-- +goose Up
-- +goose NO TRANSACTION

-- Drop the legacy tables that this deployment never had.
--
-- `00001_crawler_only_baseline.sql` is the squashed upstream baseline and still
-- creates the content model, the job queue and the metadata registries.  The
-- running database predates them (it was created before the crawler-only trim)
-- so it never had these tables, and nothing in this deployment reads or writes
-- them.  A fresh install, however, got them from 00001 -- which made a rebuilt
-- database differ from the live one in ten tables.
--
-- `IF EXISTS` keeps this migration a no-op on the live database.
--
-- Not dropped on purpose:
--   * `torrent_pieces`   -- the crawler's own storage, written when
--                           SavePieces is enabled;
--   * `torrent_reports`  -- takedown intake required by the site design;
--   * `torrent_classification_evidence` -- optional classifier evidence;
--   * `bloom_filters`, `tags`, `torrent_tags`, `tag_localizations`, ...

-- +goose StatementBegin
drop table if exists `content_collections_content`,
  `content_collections`,
  `content_attributes`,
  `content`,
  `metadata_sources`,
  `torrent_sources`,
  `torrent_hints`,
  `torrent_contents`,
  `key_values`,
  `queue_jobs`;
-- +goose StatementEnd

-- +goose Down
-- +goose NO TRANSACTION

-- The baseline (00001) recreates these tables when the chain is replayed, so
-- the Down section has nothing to do.
-- +goose StatementBegin
do 0;
-- +goose StatementEnd
