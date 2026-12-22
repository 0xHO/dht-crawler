# Changelog

本 fork 面向用户的变更全部记录在此。fork 历史始于上游基线 `e31b30d`（见
[README.md](README.md) 的 Fork notice 段）；条目链接本 fork `main` 上的提交。
fork 版本号沿用上游 `v0.10.x` 线。

遵循 [Keep a Changelog](https://keepachangelog.com/en/1.1.0/)；分类顺序与空分类
省略规则见本机 git-workflow 规范。

## [Unreleased]

### Added
- 站点数据模型：`tags`、`torrent_tags`、`torrent_reports`、`torrent_similar`、
  `tag_cooccurrence`、`tag_localizations`、`site_featured_keywords`、
  `site_index_stats_daily`（迁移 `00005`–`00018`）
- `torrents` 新增观测计数、下架状态、`category`、`heat`、`quality_flags`，并并入原
  `torrents_torrent_sources` 的 seeders/leechers 等列
- 爬虫入库即处理：`internal/enrich` 依据规则派生七类分类、热度、质量标记与标签，
  `persist` 在同一事务写入标签字典、关联与多语言名称
- 生产者脚本：标签（规则 + LLM）、分类角标、相关种子、热度质量、共现、
  标签元数据与 7 语翻译、站点统计、内容运营位、举报受理


### Changed
- **全量改名**：项目名 `bitmagnet` → `DHTCrawler`（GitHub slug `dht-crawler`，Go module `github.com/0xHO/dhtcrawler`）；二进制名 `dhtcrawler`（`373d709`）
- Docker 镜像 `ghcr.io/0xho/dht-crawler`、发行包名与 compose 服务名/容器名 `dht-crawler`（`8d5d129`、`344c055`）
- 运行时标识随改名：数据库名与用户 `dhtcrawler`、xdg 配置目录 `~/.config/dhtcrawler`（保留旧路径回退读取）、Prometheus namespace `dhtcrawler`、健康检查 `name` 字段 `dhtcrawler`（`8d5d129`）
- 文档目录 `bitmagnet.io/` → `docs/`（`3ad12e8`）
- 文档按本 fork 现状重写：删除 web UI、GraphQL、Torznab、`/import`、分类器、仪表盘与 CLI 相关页面与文案（本 fork 无 CLI，worker 随进程自动启动）
- DHT 客户端标识随改名切换：node ID 后缀与 peer ID 前缀由 `-BM0001-` 改为 `-DC0001-`（网络可见的身份变更，旧身份记录不再可比对）
- 文档不再依赖 Jekyll 站点：删除站点脚手架（`Gemfile`、`_config.yml`、`_includes/`、`_plugins/`、`_sass/`、`assets/`、`404.md`）与 Pages 发布工作流，改为仓库内纯 Markdown 文档；`Taskfile.yml` 的 `build-docsite`/`serve-docsite`、flake 的 ruby/jekyll/bundler 依赖同步移除
- CodeQL 分析矩阵移除 `ruby`（仓库已无 Ruby 代码）

**破坏性变更**：存储仅支持 MySQL 8——PostgreSQL 支持已完全移除（`bbccada`）；
现有部署需新建 MySQL 库并全量重新同步。

### Added

- 以 MySQL 8 作为主数据库后端（`bbccada`），全文检索改用 InnoDB FULLTEXT
  索引（`4caf335`）

### Changed

- 全部迁移压缩为单一 MySQL 方言基线（`1ddc498`）
- 运行面裁剪为「仅 DHT crawler + HTTP server」：最小 fx 入口，其余子系统
  启动即停（`1d2a93c`）
- 数据库健康检查组件由 `postgres` 更名为 `mysql`（`73cb0e2`）

### Removed

- GitHub Pages 发布工作流与 Jekyll 文档站脚手架（不再发布站点，文档以仓库内 Markdown 形式提供）
- PostgreSQL 后端支持（`bbccada`）
- GraphQL 服务面：gqlfx、resolvers、gql.gen 与手写转换器（`d813f43`）
- Web UI、cobra/dev 模块、reprocess CLI 与队列化应用装配（`1d2a93c`）
- 内容分类器与队列流水线，含 tmdb、protobuf 等包（`9f01709`）

### Fixed

- DHT ping 可达 AF_INET 套接字：发送前解除 IPv4-mapped IPv6 地址映射（`f236130`）
- compose 栈可实际启动：apk 镜像源、网络子网、MySQL 触发器开关、单 HTTP
  端口（`62da7f1`）
- 全新库引导不再因重复 `-- +goose Up` 标注失败（`a4c0580`）
- 可空 uint/float 列改按 int64/float64 写入；fx 启动加 10 分钟时限（`b0f400a`）
- MySQL 以全文检索参数启动、生成模型重新生成（`758c575`）
- 恢复上游 mock 导入布局（`9d69815`）
- `NullUint64.Scan` 的 nilerr/wsl lint 告警清零（`6c6ea09`）
- 种子/文件名超长导致写入失败：`torrents.name` 与 `torrent_files.path` 由
  `varchar(191)` 放宽为 `longtext`（路径唯一性改由 `path_hash` 生成列承担，
  `ef28fd1`）
