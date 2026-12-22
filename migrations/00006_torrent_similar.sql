-- +goose Up
-- +goose NO TRANSACTION

-- Materialised "more like this" table.
--
-- The site shows related torrents on the detail page.  The ranking is derived
-- from the tag graph (torrent_tag_links) plus the classification label and
-- freshness, and is materialised here so the page does not have to run a
-- self-join over ~2.5M torrents on every request.
--
-- Score components (all normalised to 0..1 before weighting):
--   tag_score    – Jaccard-like overlap over the shared tags, weighted by the
--                  rarity of each tag (a rare tag is a much stronger signal
--                  than "mp4").
--   class_score  – same non_adult_type (0.5) / same medium (0.3) / same
--                  language (0.2).
--   fresh_score  – exponential decay on the age of the candidate.
--
-- idf_weight is precomputed by the producer script (log(N / tag_count)); it
-- lets the database do the weighting without a join on the tags dictionary.

create table if not exists torrent_similar
(
  info_hash         binary(20)    not null comment '锚点种子 info hash',
  similar_info_hash binary(20)    not null comment '相似种子 info hash',
  score             double        not null comment '综合相似度 0~1',
  tag_score         double        not null default 0 comment '标签相似度分量',
  class_score       double        not null default 0 comment '分类相似度分量',
  fresh_score       double        not null default 0 comment '时效相似度分量',
  shared_tags       varchar(512)  not null default '' comment '共享标签，逗号分隔',
  idf_weight        double        not null default 0 comment '共享标签 IDF 权重之和',
  computed_at       datetime(6)   not null comment '计算时间',
  primary key (info_hash, similar_info_hash),
  key idx_torrent_similar_score (info_hash, score),
  key idx_torrent_similar_similar (similar_info_hash),
  constraint fk_torrent_similar_anchor foreign key (info_hash) references torrents (info_hash) on delete cascade,
  constraint fk_torrent_similar_candidate foreign key (similar_info_hash) references torrents (info_hash) on delete cascade
) engine = InnoDB
  default charset = utf8mb4 collate = utf8mb4_0900_ai_ci
  comment = '相似种子预计算结果';

-- +goose Down
-- +goose StatementBegin
drop table if exists torrent_similar;
-- +goose StatementEnd
