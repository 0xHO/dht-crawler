-- +goose Up
-- 运营位：热门关键词白名单（设计稿 L278 / L446 HotKeywords）
--
-- 设计稿要求「热门关键词由热门标签 + 审核白名单生成，每个关键词映射唯一 slug，
-- 白名单与别名映射由运营审核上线」。因此热门关键词不是从库里直接算出来的，
-- 而是一份人工审核过的运营清单：keyword 是界面上显示的词，slug 指向一个
-- 唯一的标签页。position 决定首页热词区（最多 12 个）的展示顺序。
CREATE TABLE IF NOT EXISTS site_featured_keywords (
  id int unsigned NOT NULL AUTO_INCREMENT,
  keyword varchar(191) NOT NULL COMMENT '界面显示的关键词',
  slug varchar(191) NOT NULL COMMENT '映射到的唯一标签 slug',
  locale varchar(16) NOT NULL DEFAULT 'zh-CN' COMMENT '所属语言',
  position int unsigned NOT NULL DEFAULT 0 COMMENT '展示顺序，越小越靠前',
  enabled tinyint(1) NOT NULL DEFAULT 1 COMMENT '是否上线',
  starts_at datetime(6) DEFAULT NULL COMMENT '生效时间，空表示不限',
  ends_at datetime(6) DEFAULT NULL COMMENT '失效时间，空表示不限',
  created_at datetime(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  updated_at datetime(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
  PRIMARY KEY (id),
  UNIQUE KEY uq_site_featured_keywords_locale_keyword (locale, keyword),
  KEY idx_site_featured_keywords_locale_enabled_position (locale, enabled, position)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='热门关键词运营位白名单';

-- +goose Down
DROP TABLE IF EXISTS site_featured_keywords;
