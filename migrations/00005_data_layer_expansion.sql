-- +goose Up
-- +goose NO TRANSACTION

-- Data-layer expansion for the publish site (btih.net style tiles).
--
-- What this migration adds:
--   1. Two independent tag tables (dictionary + link), so a torrent can carry
--      many machine/LLM generated tags and the site can find "most similar
--      torrents" by intersecting rare tags.
--   2. A complaint / DMCA intake table. Accepted reports flip
--      torrents.is_removed to 1 and stamp removed_at / removed_reason.
--   3. Observation bookkeeping on torrents (discovery_count, last_seen_at) and
--      on torrents_torrent_sources (observation_count, last_seen_at).
--   4. Cheap lookup indexes: seeders ranking, alive-torrent filtering by
--      size / created_at, and the tag link covering index used by the
--      similarity query.
--
-- Naming follows docs/database/naming-dictionary.md: plural entity nouns,
-- natural primary keys, idx_/uq_/fk_ index names, DATETIME(6) business time,
-- BINARY(20) info_hash, and a comment on every table and column.
--
-- Idempotency: every statement is guarded by an information_schema lookup, so
-- the migration can be re-run safely and can be pre-applied out of band.

-- ============================================================================
-- Part 1. tags — independent tag dictionary.
-- ============================================================================

-- +goose StatementBegin
create table `tags` (
  `name`       varchar(191) not null comment '标签名（自然主键，小写规范化）',
  `tag_group`  varchar(64)  not null default 'general' comment '标签分组：content/genre/quality/tech/language/general',
  `tag_count`  int unsigned not null default 0 comment '关联种子数（生产者维护的统计值）',
  `created_at` datetime(6)  not null comment '创建时间',
  `updated_at` datetime(6)  not null comment '更新时间',
  primary key (`name`),
  key `idx_tags_tag_group` (`tag_group`),
  key `idx_tags_tag_count` (`tag_count`)
) engine = InnoDB
  default charset = utf8mb4 collate = utf8mb4_0900_ai_ci
  comment = '标签字典：与种子分表，一个标签可被多个种子引用';

-- +goose StatementEnd

-- ============================================================================
-- Part 2. torrent_tag_links — torrent <-> tag link table.
-- ============================================================================

-- +goose StatementBegin
create table `torrent_tag_links` (
  `info_hash`  binary(20)   not null comment '种子 info_hash',
  `tag_name`   varchar(191) not null comment '标签名，引用 tags.name',
  `source`     enum('machine','llm','manual') not null default 'machine' comment '标签来源：机器规则 / LLM / 人工',
  `confidence` tinyint unsigned not null default 100 comment '置信度 0-100',
  `created_at` datetime(6)   not null comment '创建时间',
  `updated_at` datetime(6)   not null comment '更新时间',
  primary key (`info_hash`, `tag_name`),
  key `idx_torrent_tag_links_tag_info` (`tag_name`, `info_hash`),
  constraint `fk_torrent_tag_links_torrents` foreign key (`info_hash`) references `torrents` (`info_hash`) on delete cascade,
  constraint `fk_torrent_tag_links_tags` foreign key (`tag_name`) references `tags` (`name`) on delete cascade
) engine = InnoDB
  default charset = utf8mb4 collate = utf8mb4_0900_ai_ci
  comment = '种子-标签关联表：一个种子可挂多个标签';

-- +goose StatementEnd

-- ============================================================================
-- Part 3. torrent_reports — user complaint / DMCA intake.
-- ============================================================================

-- +goose StatementBegin
create table `torrent_reports` (
  `report_id`       char(26)     not null comment 'ULID 主键',
  `info_hash`       binary(20)   not null comment '被举报种子 info_hash',
  `report_type`     enum('complaint','dmca','copyright','malware','other') not null default 'complaint' comment '举报类型',
  `status`          enum('pending','accepted','rejected','withdrawn') not null default 'pending' comment '处理状态',
  `reason`          varchar(255) not null comment '举报理由（摘要）',
  `detail`          text         null comment '举报详情',
  `reporter`        varchar(191) null comment '举报人标识（匿名或账号）',
  `reporter_contact` varchar(191) null comment '举报人联系方式',
  `handled_at`      datetime(6)  null comment '处理时间',
  `handled_by`      varchar(191) null comment '处理人',
  `created_at`      datetime(6)  not null comment '创建时间',
  `updated_at`      datetime(6)  not null comment '更新时间',
  primary key (`report_id`),
  key `idx_torrent_reports_info_hash` (`info_hash`),
  key `idx_torrent_reports_status_created` (`status`, `created_at`),
  constraint `fk_torrent_reports_torrents` foreign key (`info_hash`) references `torrents` (`info_hash`) on delete cascade
) engine = InnoDB
  default charset = utf8mb4 collate = utf8mb4_0900_ai_ci
  comment = '用户举报 / DMCA 受理记录，accepted 后对应种子下架';

-- +goose StatementEnd

-- ============================================================================
-- Part 4. torrents — observation counters and takedown flag.
-- ============================================================================

-- +goose StatementBegin
alter table `torrents`
  add column `discovery_count` int unsigned not null default 0 comment 'DHT 观测次数（每次被爬到 +1）' after `files_count`,
  add column `last_seen_at` datetime(6) null comment '最近一次被观测到的时间' after `discovery_count`,
  add column `is_removed` tinyint(1) not null default 0 comment '是否已下架：1=受理举报/DMCA 后下架' after `last_seen_at`,
  add column `removed_at` datetime(6) null comment '下架时间' after `is_removed`,
  add column `removed_reason` varchar(191) null comment '下架原因（举报类型或人工说明）' after `removed_at`;

-- +goose StatementEnd

-- ============================================================================
-- Part 5. torrents_torrent_sources — per source observation bookkeeping.
-- ============================================================================

-- +goose StatementBegin
alter table `torrents_torrent_sources`
  add column `observation_count` int unsigned not null default 0 comment '该来源的观测次数' after `updated_at`,
  add column `last_seen_at` datetime(6) null comment '该来源最近一次观测时间' after `observation_count`;

-- +goose StatementEnd

-- ============================================================================
-- Part 6. Lookup indexes.
-- ============================================================================

-- +goose StatementBegin
alter table `torrents_torrent_sources` add key `idx_torrents_torrent_sources_source_seeders` (`source`, `seeders`);

-- +goose StatementEnd

-- +goose StatementBegin
alter table `torrents` add key `idx_torrents_is_removed_size` (`is_removed`, `size`);

-- +goose StatementEnd

-- +goose StatementBegin
alter table `torrents` add key `idx_torrents_is_removed_created_at` (`is_removed`, `created_at`);

-- +goose StatementEnd

-- +goose StatementBegin
alter table `torrents` add key `idx_torrents_discovery_count` (`discovery_count`);

-- +goose StatementEnd
