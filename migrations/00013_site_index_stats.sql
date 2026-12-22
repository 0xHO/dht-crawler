-- +goose Up
-- 站点统计快照：服务状态页 /status 与知识库《索引观察》所需的库内聚合指标
--
-- 设计稿 /status 页要求四张指标卡：索引收录资源数、新增收录速率、待同步任务、
-- 最早任务等待时间。收录相关的两项可直接从 torrents 表算出；「待同步任务」
-- 与「最早任务等待时间」在 crawler-only 形态下没有队列可依（没有元数据同步
-- 作业），因此这里只固化收录侧的口径，任务侧留给站点服务自行记录。
--
-- 《索引观察》一篇知识库文章需要按日粒度的收录曲线，快照表可直接支撑，
-- 避免每次渲染文章都去扫三百万行 torrents。
CREATE TABLE IF NOT EXISTS site_index_stats_daily (
  stat_date date NOT NULL COMMENT '统计日',
  indexed_total int unsigned NOT NULL DEFAULT 0 COMMENT '当日在架种子累计数',
  new_indexed int unsigned NOT NULL DEFAULT 0 COMMENT '当日新增收录数',
  removed_total int unsigned NOT NULL DEFAULT 0 COMMENT '当日累计下架数',
  tagged_total int unsigned NOT NULL DEFAULT 0 COMMENT '当日累计已打标签种子数',
  similar_total int unsigned NOT NULL DEFAULT 0 COMMENT '当日累计相关种子关系数',
  discovered_total bigint unsigned NOT NULL DEFAULT 0 COMMENT '累计网络发现次数',
  updated_at datetime(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
  PRIMARY KEY (stat_date),
  KEY idx_site_index_stats_daily_updated (updated_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='站点每日收录统计快照';

-- +goose Down
DROP TABLE IF EXISTS site_index_stats_daily;
