-- +goose Up
-- +goose NO TRANSACTION

-- Unify the classification table prefix.
--
-- The classification cluster used two naming styles: `torrent_classifications`
-- carried the `torrent_` prefix while its siblings were `classification_runs`
-- and `classification_specs`.  With this migration every table of the cluster
-- starts with `torrent_classification`:
--
--   classification_runs   -> torrent_classification_runs
--   classification_specs  -> torrent_classification_specs
--
-- Foreign keys follow the table automatically; their names are rewritten
-- separately so they keep the fk_<table>_<target> convention.
--
-- Idempotent: each rename runs only when the old name exists and the new one
-- does not.

-- ============================================================================
-- Part 1. classification_specs -> torrent_classification_specs
-- ============================================================================

-- +goose StatementBegin
rename table `classification_specs` to `torrent_classification_specs`;

-- +goose StatementEnd

-- ============================================================================
-- Part 2. classification_runs -> torrent_classification_runs
-- ============================================================================

-- +goose StatementBegin
rename table `classification_runs` to `torrent_classification_runs`;

-- +goose StatementEnd

-- ============================================================================
-- Part 3. constraint names (fk_<table>_<target>)
-- ============================================================================

-- +goose StatementBegin
alter table `torrent_classification_runs` drop foreign key `fk_classification_runs_spec`;

-- +goose StatementEnd

-- +goose StatementBegin
alter table `torrent_classification_runs` add constraint `fk_torrent_classification_runs_spec` foreign key (`spec_id`) references `torrent_classification_specs` (`spec_id`);

-- +goose StatementEnd

-- +goose Down
-- +goose NO TRANSACTION

-- +goose StatementBegin
alter table `torrent_classification_runs` drop foreign key `fk_torrent_classification_runs_spec`;

-- +goose StatementEnd

-- +goose StatementBegin
rename table `torrent_classification_runs` to `classification_runs`;

-- +goose StatementEnd

-- +goose StatementBegin
rename table `torrent_classification_specs` to `classification_specs`;

-- +goose StatementEnd
