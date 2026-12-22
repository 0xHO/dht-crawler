-- +goose Up
-- 标签多语言本地化（设计稿 L102 / L274）
--
-- 设计稿要求标签实体维护「slug、默认英文显示名、可选的本地化显示名、别名、
-- 简介、关联种子数、热度、状态」，并且要支持 11 语界面（M1）。单个
-- `tags.localized_name` 列只能放一种语言，放不下 11 语，因此本地化名称与简介
-- 单独建表：每个标签每个语言一行，未翻译的语言回退到英文原名。
CREATE TABLE IF NOT EXISTS tag_localizations (
  id int unsigned NOT NULL AUTO_INCREMENT,
  tag_slug varchar(191) NOT NULL COMMENT 'tags.slug',
  locale varchar(16) NOT NULL COMMENT '语言标签，如 zh-CN / en / ja',
  display_name varchar(191) DEFAULT NULL COMMENT '本地化显示名',
  description varchar(512) DEFAULT NULL COMMENT '本地化简介',
  created_at datetime(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  updated_at datetime(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
  PRIMARY KEY (id),
  UNIQUE KEY uq_tag_localizations_slug_locale (tag_slug, locale)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='标签多语言本地化名称与简介';

-- +goose Down
DROP TABLE IF EXISTS tag_localizations;
