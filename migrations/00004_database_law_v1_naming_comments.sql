-- +goose Up
-- +goose NO TRANSACTION

-- Bring the live schema in line with ~/.dsh/memory/raw/database-dev-law-v1.md
-- (naming, comments, type consistency). Behaviour of the crawler is unchanged;
-- this migration only renames and annotates.
--
-- What changes:
--   1. Classification and enrichment DDL stop being hand-run schema.sql files
--      and become part of the goose chain. Part 1 creates them for fresh
--      databases with their pre-migration shape; on an existing database that
--      block is a no-op.
--   2. Naming fixes: reserved word `key`, type-name column `bytes`, unprefixed
--      bool `private`, singular table names, non-conforming index/FK names.
--   3. Type consistency: every info_hash is BINARY(20); every business time is
--      DATETIME(6); timestamps are not mixed inside one table.
--   4. Comments on every table and column (law §3.6, blocking condition).
--
-- Deliberately NOT changed here (see docs/database/naming-dictionary.md):
--   - database name `dhtcrawler` -> `dhtcrawler_main` (deployment-level rename)
--   - primary keys are natural keys (info_hash / composite), not `id`
--   - `torrent_classification_evidence` and `work_metadata` stay singular
--     (uncountable English nouns)

-- MySQL has no COMMENT clause on ALTER DATABASE; the database comment lives in
-- docs/database/naming-dictionary.md instead.
alter database `dhtcrawler`
  character set utf8mb4 collate utf8mb4_0900_ai_ci;

-- ============================================================================
-- Part 1. Classification and enrichment storage, pre-migration definition.
-- Exact original DDL of dht-classification/schema.sql plus the two enrichment
-- tables. Each create is guarded: it is skipped when either the pre-migration
-- name or the final name already exists, so a partially applied run (or a
-- database that already carries the renamed tables) can be resumed safely.
-- ============================================================================


-- create classification_spec unless it already exists under either name
set @ddl = (select if((select count(*) from information_schema.tables where table_schema = database() and table_name in ('classification_spec','classification_specs')) > 0, 'do 0',
  'create table if not exists classification_spec ( spec_id smallint unsigned not null auto_increment, version varchar(16) not null, spec_hash binary(16) not null, created_at timestamp not null default current_timestamp, metrics json null, primary key (spec_id), unique key classification_spec_version_uq (version) ) engine=innodb default charset=utf8mb4'));
prepare st from @ddl;
execute st;
deallocate prepare st;

-- create classification_run unless it already exists under either name
set @ddl = (select if((select count(*) from information_schema.tables where table_schema = database() and table_name in ('classification_run','classification_runs')) > 0, 'do 0',
  'create table if not exists classification_run ( run_id smallint unsigned not null auto_increment, spec_id smallint unsigned not null, started_at datetime not null, finished_at datetime null, corpus_size int unsigned not null, n_adult int unsigned not null default 0, n_non_adult int unsigned not null default 0, n_unknown int unsigned not null default 0, n_quarantine int unsigned not null default 0, notes varchar(255) null, primary key (run_id), key classification_run_spec_idx (spec_id), constraint classification_run_spec_fk foreign key (spec_id) references classification_spec (spec_id) ) engine=innodb default charset=utf8mb4'));
prepare st from @ddl;
execute st;
deallocate prepare st;

-- create torrent_classification unless it already exists under either name
set @ddl = (select if((select count(*) from information_schema.tables where table_schema = database() and table_name in ('torrent_classification','torrent_classifications')) > 0, 'do 0',
  'create table if not exists torrent_classification ( info_hash binary(20) not null, run_id smallint unsigned not null, content_class tinyint unsigned not null, non_adult_type tinyint unsigned not null default 0, adult_subtypes smallint unsigned not null default 0, language tinyint unsigned not null default 0, medium tinyint unsigned not null default 0, flags tinyint unsigned not null default 0, confidence tinyint unsigned not null, score tinyint not null, rule_mask binary(4) not null, decided_by tinyint unsigned not null default 0, primary key (info_hash), key torrent_classification_class_score_idx (content_class, score) ) engine=innodb default charset=utf8mb4 row_format=compressed key_block_size=8'));
prepare st from @ddl;
execute st;
deallocate prepare st;

-- create torrent_quarantine unless it already exists under either name
set @ddl = (select if((select count(*) from information_schema.tables where table_schema = database() and table_name in ('torrent_quarantine','torrent_quarantines')) > 0, 'do 0',
  'create table if not exists torrent_quarantine ( info_hash binary(20) not null, run_id smallint unsigned not null, indicator tinyint unsigned not null, review_status tinyint unsigned not null default 0, flagged_at timestamp not null default current_timestamp, reviewed_at timestamp null, primary key (info_hash), key torrent_quarantine_status_idx (review_status) ) engine=innodb default charset=utf8mb4'));
prepare st from @ddl;
execute st;
deallocate prepare st;

-- create torrent_classification_evidence unless it already exists under either name
set @ddl = (select if((select count(*) from information_schema.tables where table_schema = database() and table_name in ('torrent_classification_evidence')) > 0, 'do 0',
  'create table if not exists torrent_classification_evidence ( info_hash binary(20) not null, rule_id smallint unsigned not null, field tinyint unsigned not null, matched_text varchar(64) not null, weight tinyint not null, primary key (info_hash, rule_id, field), constraint torrent_classification_evidence_fk foreign key (info_hash) references torrent_classification (info_hash) on delete cascade ) engine=innodb default charset=utf8mb4'));
prepare st from @ddl;
execute st;
deallocate prepare st;

-- create torrent_external_ref unless it already exists under either name
set @ddl = (select if((select count(*) from information_schema.tables where table_schema = database() and table_name in ('torrent_external_ref','torrent_external_refs')) > 0, 'do 0',
  "create table if not exists torrent_external_ref ( info_hash binary(20) not null, source enum('wikidata','wikipedia','imdb','douban') not null, external_id varchar(255) not null, external_url varchar(1024) not null, match_grade enum('A','B') not null, match_method varchar(32) not null, run_id varchar(32) not null, created_at datetime not null default current_timestamp, updated_at datetime not null default current_timestamp on update current_timestamp, primary key (info_hash, source, external_id), key idx_external (source, external_id), key idx_run (run_id) ) engine=innodb default charset=utf8mb4"));
prepare st from @ddl;
execute st;
deallocate prepare st;

-- create work_metadata unless it already exists under either name
set @ddl = (select if((select count(*) from information_schema.tables where table_schema = database() and table_name in ('work_metadata')) > 0, 'do 0',
  "create table if not exists work_metadata ( source enum('wikidata','wikipedia','imdb','douban') not null, external_id varchar(255) not null, title_en varchar(512) null, title_zh varchar(512) null, title_ja varchar(512) null, original_title varchar(512) null, description_zh varchar(1000) null, description_en varchar(1000) null, release_year smallint unsigned null, work_type varchar(32) null, country varchar(128) null, original_lang varchar(64) null, genres_json json null, imdb_id varchar(32) null, poster_url varchar(1024) null, source_url varchar(1024) not null, run_id varchar(32) not null, fetched_at datetime not null default current_timestamp, updated_at datetime not null default current_timestamp on update current_timestamp, primary key (source, external_id), key idx_imdb (imdb_id), key idx_run (run_id) ) engine=innodb default charset=utf8mb4"));
prepare st from @ddl;
execute st;
deallocate prepare st;

-- ============================================================================
-- Part 2. Renames (idempotent: skipped when the final name is already in place).
-- ============================================================================


-- table rename classification_spec -> classification_specs
set @ddl = (select if((select count(*) from information_schema.tables where table_schema = database() and table_name = 'classification_specs') > 0, 'do 0',
  'rename table classification_spec to classification_specs'));
prepare st from @ddl;
execute st;
deallocate prepare st;

-- table rename classification_run -> classification_runs
set @ddl = (select if((select count(*) from information_schema.tables where table_schema = database() and table_name = 'classification_runs') > 0, 'do 0',
  'rename table classification_run to classification_runs'));
prepare st from @ddl;
execute st;
deallocate prepare st;

-- table rename torrent_classification -> torrent_classifications
set @ddl = (select if((select count(*) from information_schema.tables where table_schema = database() and table_name = 'torrent_classifications') > 0, 'do 0',
  'rename table torrent_classification to torrent_classifications'));
prepare st from @ddl;
execute st;
deallocate prepare st;

-- table rename torrent_quarantine -> torrent_quarantines
set @ddl = (select if((select count(*) from information_schema.tables where table_schema = database() and table_name = 'torrent_quarantines') > 0, 'do 0',
  'rename table torrent_quarantine to torrent_quarantines'));
prepare st from @ddl;
execute st;
deallocate prepare st;

-- table rename torrent_external_ref -> torrent_external_refs
set @ddl = (select if((select count(*) from information_schema.tables where table_schema = database() and table_name = 'torrent_external_refs') > 0, 'do 0',
  'rename table torrent_external_ref to torrent_external_refs'));
prepare st from @ddl;
execute st;
deallocate prepare st;


-- reserved word `key`, type name `bytes`, unprefixed boolean, ambiguous nouns

-- column rename bloom_filters.key -> filter_key
set @ddl = (select if((select count(*) from information_schema.columns where table_schema = database() and table_name = 'bloom_filters' and column_name = 'key') = 0, 'do 0',
  'alter table bloom_filters rename column `key` to filter_key'));
prepare st from @ddl;
execute st;
deallocate prepare st;

-- column rename bloom_filters.bytes -> filter_payload
set @ddl = (select if((select count(*) from information_schema.columns where table_schema = database() and table_name = 'bloom_filters' and column_name = 'bytes') = 0, 'do 0',
  'alter table bloom_filters rename column `bytes` to filter_payload'));
prepare st from @ddl;
execute st;
deallocate prepare st;

-- column rename torrents.private -> is_private
set @ddl = (select if((select count(*) from information_schema.columns where table_schema = database() and table_name = 'torrents' and column_name = 'private') = 0, 'do 0',
  'alter table torrents rename column `private` to is_private'));
prepare st from @ddl;
execute st;
deallocate prepare st;

-- column rename torrent_classification_evidence.field -> match_field
set @ddl = (select if((select count(*) from information_schema.columns where table_schema = database() and table_name = 'torrent_classification_evidence' and column_name = 'field') = 0, 'do 0',
  'alter table torrent_classification_evidence rename column `field` to match_field'));
prepare st from @ddl;
execute st;
deallocate prepare st;

-- column rename torrent_external_refs.run_id -> enrich_run_id
set @ddl = (select if((select count(*) from information_schema.columns where table_schema = database() and table_name = 'torrent_external_refs' and column_name = 'run_id') = 0, 'do 0',
  'alter table torrent_external_refs rename column `run_id` to enrich_run_id'));
prepare st from @ddl;
execute st;
deallocate prepare st;

-- column rename work_metadata.run_id -> enrich_run_id
set @ddl = (select if((select count(*) from information_schema.columns where table_schema = database() and table_name = 'work_metadata' and column_name = 'run_id') = 0, 'do 0',
  'alter table work_metadata rename column `run_id` to enrich_run_id'));
prepare st from @ddl;
execute st;
deallocate prepare st;

-- ============================================================================
-- Part 2b. Classification projection columns on `torrents`.
-- These seven columns were added by the hand-run classification step, not by
-- the goose chain. Add them on a fresh database; on the live database this is
-- a no-op. MySQL 8 has no ADD COLUMN IF NOT EXISTS, so each add is guarded.
-- ============================================================================

set @ddl = (select if(count(*) = 1, 'do 0',
  'alter table `torrents` add column `content_class` tinyint unsigned null')
  from information_schema.columns
  where table_schema = database() and table_name = 'torrents' and column_name = 'content_class');
prepare st from @ddl;
execute st;
deallocate prepare st;

set @ddl = (select if(count(*) = 1, 'do 0',
  'alter table `torrents` add column `non_adult_type` tinyint unsigned null')
  from information_schema.columns
  where table_schema = database() and table_name = 'torrents' and column_name = 'non_adult_type');
prepare st from @ddl;
execute st;
deallocate prepare st;

set @ddl = (select if(count(*) = 1, 'do 0',
  'alter table `torrents` add column `adult_subtypes` smallint unsigned null')
  from information_schema.columns
  where table_schema = database() and table_name = 'torrents' and column_name = 'adult_subtypes');
prepare st from @ddl;
execute st;
deallocate prepare st;

set @ddl = (select if(count(*) = 1, 'do 0',
  'alter table `torrents` add column `content_flags` tinyint unsigned null')
  from information_schema.columns
  where table_schema = database() and table_name = 'torrents' and column_name = 'content_flags');
prepare st from @ddl;
execute st;
deallocate prepare st;

set @ddl = (select if(count(*) = 1, 'do 0',
  'alter table `torrents` add column `class_confidence` tinyint unsigned null')
  from information_schema.columns
  where table_schema = database() and table_name = 'torrents' and column_name = 'class_confidence');
prepare st from @ddl;
execute st;
deallocate prepare st;

set @ddl = (select if(count(*) = 1, 'do 0',
  'alter table `torrents` add column `class_score` tinyint null')
  from information_schema.columns
  where table_schema = database() and table_name = 'torrents' and column_name = 'class_score');
prepare st from @ddl;
execute st;
deallocate prepare st;

set @ddl = (select if(count(*) = 1, 'do 0',
  'alter table `torrents` add column `classified_at` timestamp null default current_timestamp on update current_timestamp')
  from information_schema.columns
  where table_schema = database() and table_name = 'torrents' and column_name = 'classified_at');
prepare st from @ddl;
execute st;
deallocate prepare st;

-- ============================================================================
-- Part 3. Type consistency and comments (single rebuild per table).
-- ============================================================================

alter table torrents
  modify column info_hash     binary(20)   not null comment '种子 info_hash（BitTorrent v1，20 字节 SHA-1）',
  modify column name          longtext     not null comment '种子名称（原始，未清洗）',
  modify column size          bigint       not null comment '种子内容总字节数',
  modify column is_private    tinyint(1)   not null comment '是否私有种子：1 私有，0 公开',
  modify column created_at    datetime(6)  not null comment '记录创建时间',
  modify column updated_at    datetime(6)  not null comment '记录最后更新时间',
  modify column files_status  enum('no_info','single','multi','over_threshold') not null default 'no_info' comment '文件清单解析状态',
  modify column extension     varchar(191) generated always as ((case when ((files_status = _utf8mb4'single') and regexp_like(lower(name),_utf8mb4'[^/.]+\\.[a-z0-9]+$')) then regexp_substr(lower(name),_utf8mb4'[a-z0-9]+$') end)) stored comment '由名称推导的扩展名（生成列，仅单文件且末尾形如 .ext 时非空）',
  modify column files_count   int          null comment '文件数量（文件清单未解析时为 NULL）',
  modify column content_class tinyint unsigned null comment '内容分类投影：0 非色情 1 色情 2 未知 3 隔离复核',
  modify column non_adult_type tinyint unsigned null comment '非色情内容类型代码（见 spec.yml storage.code_tables）',
  modify column adult_subtypes smallint unsigned null comment '色情子类型位图（见 spec.yml storage.code_tables）',
  modify column content_flags tinyint unsigned null comment '风险标记位图：bit0 疑似 CSAM bit1 疑似兽交 bit2 其他违法',
  modify column class_confidence tinyint unsigned null comment '分类置信度 0-100',
  modify column class_score   tinyint      null comment '分类规则得分（有符号）',
  modify column classified_at datetime(6)  null comment '最近一次分类回填时间',
  comment = '种子主表：一条种子一行，按 info_hash 去重',
  default charset = utf8mb4 collate = utf8mb4_0900_ai_ci;

alter table torrents_torrent_sources
  modify column source      varchar(64)  not null comment '来源标识（dht 或外部导入源名）',
  modify column info_hash   binary(20)   not null comment '种子 info_hash',
  modify column import_id   varchar(191) null comment '来源侧导入批次或记录标识',
  modify column seeders     int          null comment '来源报告的做种数',
  modify column leechers    int          null comment '来源报告的下载数',
  modify column published_at datetime(6) null comment '来源侧发布时间',
  modify column created_at  datetime(6)  not null comment '记录创建时间',
  modify column updated_at  datetime(6)  not null comment '记录最后更新时间',
  comment = '种子来源关联表：记录每个种子在各来源的上架信息',
  default charset = utf8mb4 collate = utf8mb4_0900_ai_ci;

alter table torrent_pieces
  modify column info_hash    binary(20)  not null comment '种子 info_hash',
  modify column piece_length bigint      not null comment '分片长度（字节）',
  modify column pieces       longblob    not null comment '分片哈希串（原始 BLOB）',
  modify column created_at   datetime(6) not null comment '记录创建时间',
  comment = '种子分片信息表：每个种子一行',
  default charset = utf8mb4 collate = utf8mb4_0900_ai_ci;

alter table bloom_filters
  modify column filter_key     varchar(64) not null comment '过滤器名称',
  modify column filter_payload longblob    not null comment '序列化后的位图数据',
  modify column created_at     datetime(6) not null comment '记录创建时间',
  modify column updated_at     datetime(6) not null comment '记录最后更新时间',
  comment = '布隆过滤器持久化表：按过滤器名保存位图',
  default charset = utf8mb4 collate = utf8mb4_0900_ai_ci;

alter table torrent_file_lists
  modify column info_hash   binary(20)  not null comment '种子 info_hash',
  modify column paths       mediumtext  not null comment '文件路径列表（换行分隔，路径内换行与反斜杠已转义）',
  modify column sizes       mediumtext  not null comment '文件大小列表（逗号分隔，与 paths 逐项对应）',
  modify column files_count int         not null comment '文件数量',
  modify column total_size  bigint      not null comment '文件总字节数',
  modify column created_at  datetime(6) not null comment '记录创建时间',
  modify column updated_at  datetime(6) not null comment '记录最后更新时间',
  comment = '种子文件清单表：按种子聚合，路径与大小以分隔符打包',
  default charset = utf8mb4 collate = utf8mb4_0900_ai_ci;

alter table classification_specs
  modify column spec_id    smallint unsigned not null auto_increment comment '规则版本自增主键',
  modify column version    varchar(16)  not null comment '规则版本号',
  modify column spec_hash  binary(16)   not null comment 'spec.yml 字节的 MD5',
  modify column created_at datetime(6)  not null default current_timestamp(6) comment '版本发布时间',
  modify column metrics    json         null comment '该版本的评测指标',
  comment = '分类规则版本表：一行一个已发布规则',
  default charset = utf8mb4 collate = utf8mb4_0900_ai_ci;

alter table classification_runs
  modify column run_id      smallint unsigned not null auto_increment comment '运行批次自增主键',
  modify column spec_id     smallint unsigned not null comment '所用规则版本 ID',
  modify column started_at  datetime(6) not null comment '运行开始时间',
  modify column finished_at datetime(6) null comment '运行结束时间（运行中为 NULL）',
  modify column corpus_size int unsigned not null comment '参与分类的种子数',
  modify column n_adult     int unsigned not null default 0 comment '判为色情的数量',
  modify column n_non_adult int unsigned not null default 0 comment '判为非色情的数量',
  modify column n_unknown   int unsigned not null default 0 comment '判为未知的数量',
  modify column n_quarantine int unsigned not null default 0 comment '进入隔离复核的数量',
  modify column notes       varchar(255) null comment '备注',
  comment = '分类运行批次表：一行一次运行，用于回归对比',
  default charset = utf8mb4 collate = utf8mb4_0900_ai_ci;

alter table torrent_classifications
  modify column info_hash      binary(20) not null comment '种子 info_hash',
  modify column run_id         smallint unsigned not null comment '产生该结果的运行批次 ID',
  modify column content_class  tinyint unsigned not null comment '内容分类：0 非色情 1 色情 2 未知 3 隔离复核',
  modify column non_adult_type tinyint unsigned not null default 0 comment '非色情内容类型代码',
  modify column adult_subtypes smallint unsigned not null default 0 comment '色情子类型位图',
  modify column language       tinyint unsigned not null default 0 comment '语言代码',
  modify column medium         tinyint unsigned not null default 0 comment '介质代码：0 未知 1 视频 2 图片 3 漫画 4 混合',
  modify column flags          tinyint unsigned not null default 0 comment '风险标记位图',
  modify column confidence     tinyint unsigned not null comment '置信度 0-100',
  modify column score          tinyint not null comment '规则得分（有符号）',
  modify column rule_mask      binary(4) not null comment '命中规则位图（32 位）',
  modify column decided_by     tinyint unsigned not null default 0 comment '判定方式：0 规则 1 分数阈值 2 人工 3 导入',
  comment = '种子分类结果表：每个种子保留最新一次运行结果',
  default charset = utf8mb4 collate = utf8mb4_0900_ai_ci;

alter table torrent_classification_evidence
  modify column info_hash    binary(20) not null comment '种子 info_hash',
  modify column rule_id      smallint unsigned not null comment '命中规则 ID',
  modify column match_field  tinyint unsigned not null comment '命中字段：0 名称 1 路径 2 大小 3 扩展名',
  modify column matched_text varchar(64) not null comment '命中文本片段',
  modify column weight       tinyint not null comment '规则权重',
  comment = '分类命中证据表：仅对抽样复核开启，可按规则版本重建',
  default charset = utf8mb4 collate = utf8mb4_0900_ai_ci;

alter table torrent_quarantines
  modify column info_hash     binary(20) not null comment '种子 info_hash',
  modify column run_id        smallint unsigned not null comment '产生该记录的分类运行批次 ID',
  modify column indicator     tinyint unsigned not null comment '隔离指标：1 明确未成年指标 2 歧义未成年语境且含明确行为',
  modify column review_status tinyint unsigned not null default 0 comment '复核状态：0 新入队 1 确认 2 误报',
  modify column flagged_at    datetime(6) not null default current_timestamp(6) comment '进入隔离队列时间',
  modify column reviewed_at   datetime(6) null comment '人工复核时间',
  comment = '分类复核隔离队列表：仅存哈希与指标码',
  default charset = utf8mb4 collate = utf8mb4_0900_ai_ci;

alter table torrent_external_refs
  modify column info_hash     binary(20) not null comment '种子 info_hash',
  modify column source        enum('wikidata','wikipedia','imdb','douban') not null comment '外部作品库来源',
  modify column external_id   varchar(255) not null comment '外部库作品 ID',
  modify column external_url  varchar(1024) not null comment '外部库条目 URL',
  modify column match_grade   enum('A','B') not null comment '匹配置信等级',
  modify column match_method  varchar(32) not null comment '匹配方法',
  modify column enrich_run_id varchar(32) not null comment '产生该匹配的富化批次标识',
  modify column created_at    datetime(6) not null default current_timestamp(6) comment '记录创建时间',
  modify column updated_at    datetime(6) not null default current_timestamp(6) on update current_timestamp(6) comment '记录最后更新时间',
  comment = '种子与外部作品库的匹配引用表',
  default charset = utf8mb4 collate = utf8mb4_0900_ai_ci;

alter table work_metadata
  modify column source         enum('wikidata','wikipedia','imdb','douban') not null comment '外部作品库来源',
  modify column external_id    varchar(255) not null comment '外部库作品 ID',
  modify column title_en       varchar(512) null comment '英文标题',
  modify column title_zh       varchar(512) null comment '中文标题',
  modify column title_ja       varchar(512) null comment '日文标题',
  modify column original_title varchar(512) null comment '原始语言标题',
  modify column description_zh varchar(1000) null comment '中文简介（本地缓存）',
  modify column description_en varchar(1000) null comment '英文简介（本地缓存）',
  modify column release_year   smallint unsigned null comment '发行年份',
  modify column work_type      varchar(32) null comment '作品类型',
  modify column country        varchar(128) null comment '出品国家或地区',
  modify column original_lang  varchar(64) null comment '原始语言代码',
  modify column genres_json    json null comment '类型标签 JSON 数组',
  modify column imdb_id        varchar(32) null comment 'IMDb ID',
  modify column poster_url     varchar(1024) null comment '海报 URL',
  modify column source_url     varchar(1024) not null comment '来源条目 URL',
  modify column enrich_run_id  varchar(32) not null comment '产生该记录的富化批次标识',
  modify column fetched_at     datetime(6) not null default current_timestamp(6) comment '抓取时间',
  modify column updated_at     datetime(6) not null default current_timestamp(6) on update current_timestamp(6) comment '记录最后更新时间',
  comment = '外部作品元数据缓存表：按来源与外部 ID 唯一',
  default charset = utf8mb4 collate = utf8mb4_0900_ai_ci;

-- Part 3b: table comments. The CREATE statements above carry them, but a
-- CREATE is skipped whenever the table already exists (pre-existing databases
-- and resumed partial migrations), so enforce the comments explicitly.
alter table bloom_filters comment='布隆过滤器持久化表：按过滤器名保存位图';
alter table classification_runs comment='分类运行批次表：一行一次运行，用于回归对比';
alter table classification_specs comment='分类规则版本表：一行一个已发布规则';
alter table torrent_classification_evidence comment='分类命中证据表：仅对抽样复核开启，可按规则版本重建';
alter table torrent_classifications comment='种子分类结果表：每个种子保留最新一次运行结果';
alter table torrent_external_refs comment='种子与外部作品库的匹配引用表';
alter table torrent_file_lists comment='种子文件清单表：按种子聚合，路径与大小以分隔符打包';
alter table torrent_pieces comment='种子分片信息表：每个种子一行';
alter table torrent_quarantines comment='分类复核隔离队列表：仅存哈希与指标码';
alter table torrents comment='种子主表：一条种子一行，按 info_hash 去重';
alter table torrents_torrent_sources comment='种子来源关联表：记录每个种子在各来源的上架信息';
alter table work_metadata comment='外部作品元数据缓存表：按来源与外部 ID 唯一';

-- ============================================================================
-- Part 4. Index and constraint names (law §3.5).
-- Guarded on the pre-migration index name, so a resumed run is a no-op.
-- ============================================================================


-- index torrents.torrents_files_status_idx -> idx_torrents_files_status
set @ddl = (select if((select count(*) from information_schema.statistics where table_schema = database() and table_name = 'torrents' and index_name = 'torrents_files_status_idx') = 0, 'do 0',
  'alter table torrents rename index torrents_files_status_idx to idx_torrents_files_status'));
prepare st from @ddl;
execute st;
deallocate prepare st;

-- index torrents_torrent_sources.torrents_torrent_sources_seeders_idx -> idx_torrents_torrent_sources_seeders
set @ddl = (select if((select count(*) from information_schema.statistics where table_schema = database() and table_name = 'torrents_torrent_sources' and index_name = 'torrents_torrent_sources_seeders_idx') = 0, 'do 0',
  'alter table torrents_torrent_sources rename index torrents_torrent_sources_seeders_idx to idx_torrents_torrent_sources_seeders'));
prepare st from @ddl;
execute st;
deallocate prepare st;

-- index torrents_torrent_sources.torrents_torrent_sources_leechers_idx -> idx_torrents_torrent_sources_leechers
set @ddl = (select if((select count(*) from information_schema.statistics where table_schema = database() and table_name = 'torrents_torrent_sources' and index_name = 'torrents_torrent_sources_leechers_idx') = 0, 'do 0',
  'alter table torrents_torrent_sources rename index torrents_torrent_sources_leechers_idx to idx_torrents_torrent_sources_leechers'));
prepare st from @ddl;
execute st;
deallocate prepare st;

-- index torrents_torrent_sources.torrents_torrent_sources_info_hash_idx -> idx_torrents_torrent_sources_info_hash
set @ddl = (select if((select count(*) from information_schema.statistics where table_schema = database() and table_name = 'torrents_torrent_sources' and index_name = 'torrents_torrent_sources_info_hash_idx') = 0, 'do 0',
  'alter table torrents_torrent_sources rename index torrents_torrent_sources_info_hash_idx to idx_torrents_torrent_sources_info_hash'));
prepare st from @ddl;
execute st;
deallocate prepare st;

-- index torrents_torrent_sources.torrents_torrent_sources_import_id_idx -> idx_torrents_torrent_sources_import_id
set @ddl = (select if((select count(*) from information_schema.statistics where table_schema = database() and table_name = 'torrents_torrent_sources' and index_name = 'torrents_torrent_sources_import_id_idx') = 0, 'do 0',
  'alter table torrents_torrent_sources rename index torrents_torrent_sources_import_id_idx to idx_torrents_torrent_sources_import_id'));
prepare st from @ddl;
execute st;
deallocate prepare st;

-- index torrents_torrent_sources.torrents_torrent_sources_created_at_idx -> idx_torrents_torrent_sources_created_at
set @ddl = (select if((select count(*) from information_schema.statistics where table_schema = database() and table_name = 'torrents_torrent_sources' and index_name = 'torrents_torrent_sources_created_at_idx') = 0, 'do 0',
  'alter table torrents_torrent_sources rename index torrents_torrent_sources_created_at_idx to idx_torrents_torrent_sources_created_at'));
prepare st from @ddl;
execute st;
deallocate prepare st;

-- index torrents_torrent_sources.torrents_torrent_sources_updated_at_idx -> idx_torrents_torrent_sources_updated_at
set @ddl = (select if((select count(*) from information_schema.statistics where table_schema = database() and table_name = 'torrents_torrent_sources' and index_name = 'torrents_torrent_sources_updated_at_idx') = 0, 'do 0',
  'alter table torrents_torrent_sources rename index torrents_torrent_sources_updated_at_idx to idx_torrents_torrent_sources_updated_at'));
prepare st from @ddl;
execute st;
deallocate prepare st;

-- index classification_specs.classification_spec_version_uq -> uq_classification_specs_version
set @ddl = (select if((select count(*) from information_schema.statistics where table_schema = database() and table_name = 'classification_specs' and index_name = 'classification_spec_version_uq') = 0, 'do 0',
  'alter table classification_specs rename index classification_spec_version_uq to uq_classification_specs_version'));
prepare st from @ddl;
execute st;
deallocate prepare st;

-- index classification_runs.classification_run_spec_idx -> idx_classification_runs_spec_id
set @ddl = (select if((select count(*) from information_schema.statistics where table_schema = database() and table_name = 'classification_runs' and index_name = 'classification_run_spec_idx') = 0, 'do 0',
  'alter table classification_runs rename index classification_run_spec_idx to idx_classification_runs_spec_id'));
prepare st from @ddl;
execute st;
deallocate prepare st;

-- index torrent_classifications.torrent_classification_class_score_idx -> idx_torrent_classifications_content_class_score
set @ddl = (select if((select count(*) from information_schema.statistics where table_schema = database() and table_name = 'torrent_classifications' and index_name = 'torrent_classification_class_score_idx') = 0, 'do 0',
  'alter table torrent_classifications rename index torrent_classification_class_score_idx to idx_torrent_classifications_content_class_score'));
prepare st from @ddl;
execute st;
deallocate prepare st;

-- index torrent_quarantines.torrent_quarantine_status_idx -> idx_torrent_quarantines_review_status
set @ddl = (select if((select count(*) from information_schema.statistics where table_schema = database() and table_name = 'torrent_quarantines' and index_name = 'torrent_quarantine_status_idx') = 0, 'do 0',
  'alter table torrent_quarantines rename index torrent_quarantine_status_idx to idx_torrent_quarantines_review_status'));
prepare st from @ddl;
execute st;
deallocate prepare st;

-- index torrent_external_refs.idx_external -> idx_torrent_external_refs_source_external
set @ddl = (select if((select count(*) from information_schema.statistics where table_schema = database() and table_name = 'torrent_external_refs' and index_name = 'idx_external') = 0, 'do 0',
  'alter table torrent_external_refs rename index idx_external to idx_torrent_external_refs_source_external'));
prepare st from @ddl;
execute st;
deallocate prepare st;

-- index torrent_external_refs.idx_run -> idx_torrent_external_refs_enrich_run
set @ddl = (select if((select count(*) from information_schema.statistics where table_schema = database() and table_name = 'torrent_external_refs' and index_name = 'idx_run') = 0, 'do 0',
  'alter table torrent_external_refs rename index idx_run to idx_torrent_external_refs_enrich_run'));
prepare st from @ddl;
execute st;
deallocate prepare st;

-- index work_metadata.idx_imdb -> idx_work_metadata_imdb_id
set @ddl = (select if((select count(*) from information_schema.statistics where table_schema = database() and table_name = 'work_metadata' and index_name = 'idx_imdb') = 0, 'do 0',
  'alter table work_metadata rename index idx_imdb to idx_work_metadata_imdb_id'));
prepare st from @ddl;
execute st;
deallocate prepare st;

-- index work_metadata.idx_run -> idx_work_metadata_enrich_run
set @ddl = (select if((select count(*) from information_schema.statistics where table_schema = database() and table_name = 'work_metadata' and index_name = 'idx_run') = 0, 'do 0',
  'alter table work_metadata rename index idx_run to idx_work_metadata_enrich_run'));
prepare st from @ddl;
execute st;
deallocate prepare st;


-- foreign keys: drop the pre-migration name, add the final name

-- drop old FK classification_run_spec_fk
set @ddl = (select if((select count(*) from information_schema.table_constraints where constraint_schema = database() and table_name = 'classification_runs' and constraint_name = 'classification_run_spec_fk') = 0, 'do 0',
  'alter table classification_runs drop foreign key classification_run_spec_fk'));
prepare st from @ddl;
execute st;
deallocate prepare st;

-- add FK fk_classification_runs_spec
set @ddl = (select if((select count(*) from information_schema.table_constraints where constraint_schema = database() and table_name = 'classification_runs' and constraint_name = 'fk_classification_runs_spec') > 0, 'do 0',
  'alter table classification_runs add constraint fk_classification_runs_spec foreign key (spec_id) references classification_specs (spec_id)'));
prepare st from @ddl;
execute st;
deallocate prepare st;

-- drop old FK torrent_classification_evidence_fk
set @ddl = (select if((select count(*) from information_schema.table_constraints where constraint_schema = database() and table_name = 'torrent_classification_evidence' and constraint_name = 'torrent_classification_evidence_fk') = 0, 'do 0',
  'alter table torrent_classification_evidence drop foreign key torrent_classification_evidence_fk'));
prepare st from @ddl;
execute st;
deallocate prepare st;

-- add FK fk_torrent_classification_evidence_torrent
set @ddl = (select if((select count(*) from information_schema.table_constraints where constraint_schema = database() and table_name = 'torrent_classification_evidence' and constraint_name = 'fk_torrent_classification_evidence_torrent') > 0, 'do 0',
  'alter table torrent_classification_evidence add constraint fk_torrent_classification_evidence_torrent foreign key (info_hash) references torrent_classifications (info_hash) on delete cascade'));
prepare st from @ddl;
execute st;
deallocate prepare st;


-- ============================================================================
-- Part 5. Drop indexes the live database no longer carries.
-- 00001 still creates four `torrents` indexes that were dropped during the
-- 2026-12 storage-compression pass (they duplicated prefix scans the app never
-- issues, and cost write volume plus disk on a table of millions of rows).
-- Dropping them here makes a fresh chain converge on the live shape.
-- ============================================================================

set @ddl = (select if(count(*) = 0, 'do 0',
  'alter table `torrents` drop index `torrents_size_idx`')
  from information_schema.statistics
  where table_schema = database() and table_name = 'torrents' and index_name = 'torrents_size_idx');
prepare st from @ddl;
execute st;
deallocate prepare st;

set @ddl = (select if(count(*) = 0, 'do 0',
  'alter table `torrents` drop index `torrents_created_at_idx`')
  from information_schema.statistics
  where table_schema = database() and table_name = 'torrents' and index_name = 'torrents_created_at_idx');
prepare st from @ddl;
execute st;
deallocate prepare st;

set @ddl = (select if(count(*) = 0, 'do 0',
  'alter table `torrents` drop index `torrents_extension_idx`')
  from information_schema.statistics
  where table_schema = database() and table_name = 'torrents' and index_name = 'torrents_extension_idx');
prepare st from @ddl;
execute st;
deallocate prepare st;

set @ddl = (select if(count(*) = 0, 'do 0',
  'alter table `torrents` drop index `torrents_name_idx`')
  from information_schema.statistics
  where table_schema = database() and table_name = 'torrents' and index_name = 'torrents_name_idx');
prepare st from @ddl;
execute st;
deallocate prepare st;
