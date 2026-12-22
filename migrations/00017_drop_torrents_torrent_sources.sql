-- +goose Up
-- +goose NO TRANSACTION

-- Drop the per-source listing table after it was merged into `torrents`.
--
-- `00016` copied seeders / leechers / published_at / observation_count into
-- `torrents` and the crawler now reads and writes those columns directly
-- (`internal/dhtcrawler/persist.go`, `infohash_triage.go`).  This migration
-- removes the now unused table.
--
-- IMPORTANT: apply it together with the new crawler binary.  The previous
-- binary still wrote to this table inside the torrent transaction, so
-- dropping it while that binary runs would make every persist batch fail.
--
-- A schema backup was taken before the rework.  The data is preserved in
-- `torrents` (copied by `00016`).

-- +goose StatementBegin
drop table `torrents_torrent_sources`;

-- +goose StatementEnd

-- +goose Down
-- +goose NO TRANSACTION

-- Re-create the upstream shape of the table (empty: the data lives in
-- `torrents` now and is not copied back).
-- +goose StatementBegin
create table if not exists `torrents_torrent_sources`
(
  `source`      varchar(64) not null comment '来源标识（dht 或外部导入源名）',
  `info_hash`   binary(20)  not null comment '种子 info_hash',
  `import_id`   varchar(191) null comment '来源侧导入批次或记录标识',
  `seeders`     int null comment '来源报告的做种数',
  `leechers`    int null comment '来源报告的下载数',
  `published_at` datetime(6) null comment '来源侧发布时间',
  `created_at`  datetime(6) not null comment '记录创建时间',
  `updated_at`  datetime(6) not null comment '记录最后更新时间',
  primary key (`source`, `info_hash`)
) engine = InnoDB
  default charset = utf8mb4 collate = utf8mb4_0900_ai_ci
  comment = '种子来源关联表（已并入 torrents，00017 下线）';
-- +goose StatementEnd
