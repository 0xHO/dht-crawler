-- +goose Up
-- +goose NO TRANSACTION

-- Tag co-occurrence, used for the "related tags" block on a tag landing page.
--
-- The design plan asks a tag page to list "the 8 tags that co-occur most
-- often with this tag" (bt-search-site-design-plan.md, section 四).  The
-- relation can be derived from torrent_tag_links with a self join, but over
-- ~1M link rows that is a heavy query to run on every tag page request, so
-- the counts are materialised here.
--
-- torrent_tag_links is the source of truth; this table is a pure derived
-- index and can be rebuilt at any time.

-- +goose StatementBegin
create table `tag_cooccurrence` (
  `tag_name`   varchar(191) not null comment '主标签',
  `other_name` varchar(191) not null comment '共现标签',
  `shared_count` int unsigned not null default 0 comment '共同出现的种子数',
  `created_at` datetime(6) not null comment '创建时间',
  `updated_at` datetime(6) not null comment '更新时间',
  primary key (`tag_name`, `other_name`),
  key `idx_tag_cooccurrence_tag_shared` (`tag_name`, `shared_count`)
) engine = InnoDB
  default charset = utf8mb4 collate = utf8mb4_0900_ai_ci
  comment = '标签共现矩阵：用于标签页的相关标签区块';

-- +goose StatementEnd

-- +goose Down
-- +goose NO TRANSACTION

-- +goose StatementBegin
drop table `tag_cooccurrence`;

-- +goose StatementEnd
