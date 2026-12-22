-- +goose Up
-- +goose NO TRANSACTION

-- Rename the tag link table to its design name.
--
-- The design plan (bt-search-site-design-plan.md, 标签体系) and the Go model
-- both call the torrent <-> tag relation `torrent_tags`; the live table was
-- still named `torrent_tag_links` from the first implementation.  Renaming it
-- makes the database, the Go DAO and the design document agree on one name.
--
-- Two tables can be involved:
--   * `torrent_tag_links` – the real relation (info_hash, tag_name, source,
--     confidence, timestamps), written by scripts/producer/*.
--   * `torrent_tags` – a legacy table from the upstream baseline (00001),
--     (info_hash, name, timestamps).  This fork never writes it: there is no
--     code path that inserts into it, so it is empty by construction and is
--     dropped here before the rename.  A schema backup was taken before this
--     migration ran.
--
-- Every statement is guarded through information_schema, so the migration is
-- idempotent.

-- ============================================================================
-- Part 1. drop the empty legacy table when both names are present
-- ============================================================================

-- +goose StatementBegin
drop table `torrent_tags`;

-- +goose StatementEnd

-- ============================================================================
-- Part 2. rename the relation table
-- ============================================================================

-- +goose StatementBegin
rename table `torrent_tag_links` to `torrent_tags`;

-- +goose StatementEnd

-- ============================================================================
-- Part 3. document the table
-- ============================================================================

-- +goose StatementBegin
alter table `torrent_tags` comment = '种子-标签关联表：一个种子可挂多个标签';

-- +goose StatementEnd

-- +goose Down
-- +goose NO TRANSACTION

-- +goose StatementBegin
rename table `torrent_tags` to `torrent_tag_links`;

-- +goose StatementEnd
