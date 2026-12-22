# Database naming dictionary

Database: `dhtcrawler` (MySQL 8.0, InnoDB, `utf8mb4_0900_ai_ci`).
Purpose: DHT crawl results plus content classification and external-work
enrichment storage.

Schema is owned by the goose migration chain in this repository's `migrations/`.
There is no second DDL source: in the sibling `dht-classification/` project,
`schema.sql` is now only a pointer and `spec.yml` points at the migration.

- Migration that established the current naming/types/comments:
  `migrations/00004_database_law_v1_naming_comments.sql`
- It is applied automatically at crawler start (`goose.Up` in
  `internal/database/migrations/migrator.go`).

## Conventions (database-dev law v1)

| Rule | Choice here |
|---|---|
| Identifiers | `snake_case`, lowercase, ASCII; no reserved words, no type names |
| Tables | plural entity nouns (`torrents`, `classification_runs`); uncountable nouns stay singular (`work_metadata`, `torrent_classification_evidence`) |
| Prefixes | module prefix only where it disambiguates (`torrents_torrent_sources` is the GORM legacy join table; kept as-is) |
| Booleans | `is_` / `has_` prefix (`is_private`) |
| Times | business times `DATETIME(6)`; `TIMESTAMP` only for row-creation/audit columns is also acceptable, but one table must not mix the two |
| Binary ids | `BINARY(20)` for every `info_hash` |
| Charset | `utf8mb4` / `utf8mb4_0900_ai_ci` per table |
| Indexes | `idx_<table>_<columns>`, unique `uq_<table>_<columns>` (00004 renamed the indexes it touched; older indexes keep their names, e.g. `torrents_tsv_idx`, `content_tsv_idx`) |
| Foreign keys | `fk_<table>_<referenced>` |
| Comments | every table and column carries a `COMMENT` |

## Tables

| Table | Purpose |
|---|---|
| `torrents` | one row per torrent, natural key `info_hash`; also carries the merged source observation columns (`seeders`, `leechers`, `published_at`, `observation_count`) and the site projection (`category`, `heat`, `quality_flags`, `content_class`, …) |
| `torrents_torrent_sources` | per-source listing info for a torrent (merged into `torrents` by `00016`; the table itself is dropped after the new binary is deployed) |
| `torrent_sources` | known source catalog (legacy join partner) |
| `torrent_pieces` | piece length + piece hash blob per torrent (only when `SavePieces` is enabled) |
| `torrent_file_lists` | packed file paths/sizes per torrent (post-compression shape) |
| `torrent_tags` | torrent ↔ tag relation (`info_hash`, `tag_name`, `source`, `confidence`); renamed from `torrent_tag_links` by `00014` |
| `torrent_hints` | crawler hints |
| `torrent_contents` | torrent content rows |
| `bloom_filters` | persisted bloom filters (`filter_key`, `filter_payload`) |
| `key_values` | generic key/value storage |
| `queue_jobs` | job queue |
| `metadata_sources` | metadata source registry |
| `content`, `content_attributes`, `content_collections`, `content_collections_content` | content model tables |
| `torrent_classification_specs` | one row per published classification spec version (renamed by `00015`) |
| `torrent_classification_runs` | one row per classification run (renamed by `00015`) |
| `torrent_classifications` | latest classification result per torrent |
| `torrent_quarantines` | review queue (hash + indicator only, no text) |
| `torrent_classification_evidence` | optional per-rule evidence (off by default) |
| `torrent_external_refs` | torrent → external work id match (`enrich_run_id`) |
| `work_metadata` | cached structured work description per external id |
| `torrent_similar` | precomputed "more like this" pairs (`00006`) |
| `torrent_reports` | complaint / DMCA intake (`00005`); accepted reports flip `torrents.is_removed` |
| `tag_cooccurrence` | tag ↔ tag co-occurrence counts for the related-tags block (`00010`) |
| `tag_localizations` | localized tag display names and descriptions, one row per tag and locale (`00012`) |
| `site_featured_keywords` | audited homepage keyword whitelist, each keyword mapped to one tag slug (`00011`) |
| `site_index_stats_daily` | daily index snapshot used by `/status` and the knowledge base (`00013`) |

Note: on the live database only the crawl, classification, tag and enrichment
tables are present; `content*`, `key_values`, `queue_jobs`, `metadata_sources`,
`torrent_sources`, `torrent_hints` remain in `00001` for historical reasons.
`torrent_files` was dropped by `00003` and replaced by `torrent_file_lists`.
Do not add new consumers for the legacy tables.

## Rename map (00004)

| Before | After |
|---|---|
| `classification_spec` | `classification_specs` |
| `classification_run` | `classification_runs` |
| `torrent_classification` | `torrent_classifications` |
| `torrent_quarantine` | `torrent_quarantines` |
| `torrent_external_ref` | `torrent_external_refs` |
| `bloom_filters.key` | `bloom_filters.filter_key` |
| `bloom_filters.bytes` | `bloom_filters.filter_payload` |
| `torrents.private` | `torrents.is_private` |
| `torrent_classification_evidence.field` | `torrent_classification_evidence.match_field` |
| `torrent_external_refs.run_id` | `torrent_external_refs.enrich_run_id` |
| `work_metadata.run_id` | `work_metadata.enrich_run_id` |
| `classification_spec_version_uq` | `uq_classification_specs_version` |
| `classification_run_spec_idx` | `idx_classification_runs_spec_id` |
| `classification_run_spec_fk` | `fk_classification_runs_spec` |
| `torrent_classification_class_score_idx` | `idx_torrent_classifications_content_class_score` |
| `torrent_classification_evidence_fk` | `fk_torrent_classification_evidence_torrent` |
| `torrent_quarantine_status_idx` | `idx_torrent_quarantines_review_status` |
| `idx_external` / `idx_run` (refs) | `idx_torrent_external_refs_source_external` / `idx_torrent_external_refs_enrich_run` |
| `idx_imdb` / `idx_run` (work_metadata) | `idx_work_metadata_imdb_id` / `idx_work_metadata_enrich_run` |
| `torrents_files_status_idx` | `idx_torrents_files_status` |
| `torrents_torrent_sources_*_idx` | `idx_torrents_torrent_sources_*` |

## Deliberately deferred

1. **Database name** `dhtcrawler` → `dhtcrawler_main`. A database rename is a
   deployment-level change (compose `MYSQL_NAME`, dumps, every script) and needs
   explicit sign-off. Documented here so it is not silently skipped.
2. **Primary keys** stay natural (`info_hash`, composite keys) instead of a
   surrogate `id`. Changing them would rewrite every table and every query for
   no behavioural gain.
3. **`work_metadata` / `torrent_classification_evidence`** stay singular
   (uncountable nouns per the naming rules).

## Consumers touched by the rename

- Go: `internal/blocking/manager.go` (bloom filter SQL), `internal/model/torrents.gen.go`
  and `internal/database/dao/torrents.gen.go` (gorm column `is_private`; the Go
  field stays `Private` and the JSON tag stays `private`, so the HTTP API is
  unchanged).
- Python (`dht-classification`): `analysis/run_classification.py`,
  `analysis/evaluate.py`, `analysis/compare_versions.py`, `projection*.sql`.
- Docs: `dht-classification/SPEC.md`, `spec.yml`, `.research/metadata-matching/*`.

## Migration 00004 (`migrations/00004_database_law_v1_naming_comments.sql`)

- Every rename is guarded through `information_schema`, so the script is
  idempotent and also repairs a database that was only *partially* migrated by
  an interrupted earlier run.
- MySQL keeps foreign-key names unique per **schema**, not per table, hence the
  `fk_<table>_<target>` convention above and the drop-then-recreate pairs.
- The text-column conversions rebuild the big tables (`torrents`,
  `torrent_file_lists`, `torrent_classifications`). Expect a one-off downtime of
  several minutes on the current dataset; the container reports `unhealthy`
  while goose is still running and goes green afterwards.
- **Manual step for a half-migrated database**: if the interrupted run left an
  empty pre-migration table next to its new plural sibling (as happened with
  `classification_spec`), drop it by hand after verifying it is empty
  (`select count(*)`). The migration deliberately never drops tables.
- The fx start timeout that wraps goose is `DHT_CRAWLER_START_TIMEOUT`
  (default `60m`, see `internal/app/app.go`); raise it on slower disks instead
  of letting a rebuild be interrupted.
