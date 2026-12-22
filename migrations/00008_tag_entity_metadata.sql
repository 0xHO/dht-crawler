-- +goose Up
-- +goose NO TRANSACTION

-- Tag entity metadata for the publish site.
--
-- The design plan ("bt-search-site-design-plan.md", section 四 标签体系) asks the
-- tag entity to carry more than the machine tag name:
--
--   * slug                – the URL identity (/tag/{slug})
--   * display name        – default English display name
--   * localized name      – optional localised display name (see tag_localizations, 00012)
--   * aliases             – other spellings / hot-keyword aliases
--   * description         – short intro; a tag only gets a landing page when
--                           it has one and at least 3 live seeds
--   * status              – active | noindex
--   * heat                – popularity, used for the "hot keywords" list
--
-- `tags.name` already is a normalised lowercase slug, so `slug` is a copy of
-- it rather than a second source of truth.  Everything is nullable except the
-- status, so existing rows stay valid without a backfill.
--
-- The aliases are stored as a JSON array; the site reads them as-is and the
-- hot-keyword list is generated from them plus the tag heat.

-- ============================================================================
-- Part 1. tags metadata columns
-- ============================================================================

-- +goose StatementBegin
alter table `tags`
  add column `slug` varchar(191) null comment '标签 URL 标识（= name，规范化小写）' after `name`,
  add column `display_name` varchar(191) null comment '默认英文显示名' after `slug`,
  add column `aliases` json null comment '别名数组（JSON string array）' after `display_name`,
  add column `description` varchar(512) null comment '标签简介；有简介且有效种子≥3 才生成着陆页' after `aliases`,
  add column `status` enum('active', 'noindex') not null default 'active' comment '标签状态：active/noindex' after `description`,
  add column `heat` int unsigned not null default 0 comment '热度，用于热门关键词榜' after `status`;

-- +goose StatementEnd

-- +goose StatementBegin
alter table `tags` add key `idx_tags_slug` (`slug`);

-- +goose StatementEnd

-- +goose StatementBegin
alter table `tags` add key `idx_tags_heat` (`heat`);

-- +goose StatementEnd

-- The slug is the normalised name; fill it in for the existing rows.
update `tags` set `slug` = `name` where `slug` is null;

-- +goose Down
-- +goose NO TRANSACTION

-- +goose StatementBegin
alter table `tags` drop key `idx_tags_heat`;

-- +goose StatementEnd

-- +goose StatementBegin
alter table `tags` drop key `idx_tags_slug`;

-- +goose StatementEnd

-- +goose StatementBegin
alter table `tags`
  drop column `slug`,
  drop column `display_name`,
  drop column `aliases`,
  drop column `description`,
  drop column `status`,
  drop column `heat`;

-- +goose StatementEnd
