-- +goose Up
-- +goose NO TRANSACTION

-- Pack the file list per torrent into a single row.
--
-- The old torrent_files table stored one row per file, repeating the 20-byte
-- info hash, the index and two datetime(6) timestamps for every file. Its
-- primary key also carried a SHA-256 of the path, and three secondary indexes
-- (info_hash+index, size, extension) were maintained on every insert even
-- though the crawler never reads this table at runtime.
--
-- torrent_file_lists keeps the same data (paths and sizes in index order)
-- packed as newline/comma separated strings, one row per torrent, in a
-- compressed row format. Backslashes and newlines inside paths are escaped
-- ("\" -> "\\", newline -> "\n") so the newline separator stays unambiguous.

-- +goose StatementBegin
set session group_concat_max_len = 1073741824;
-- +goose StatementEnd

-- +goose StatementBegin
create table if not exists torrent_file_lists
(
  info_hash   varbinary(20) not null,
  paths       mediumtext    not null,
  sizes       mediumtext    not null,
  files_count int           not null,
  total_size  bigint        not null,
  created_at  datetime(6)   not null,
  updated_at  datetime(6)   not null,
  primary key (info_hash)
) engine = InnoDB
  default charset = utf8mb4 collate = utf8mb4_0900_ai_ci
  row_format = COMPRESSED key_block_size = 2;
-- +goose StatementEnd

-- +goose StatementBegin
insert into torrent_file_lists (info_hash, paths, sizes, files_count, total_size, created_at, updated_at)
select info_hash,
       group_concat(replace(replace(path, '\\', '\\\\'), '\n', '\\n') order by `index` separator '\n'),
       group_concat(size order by `index` separator ','),
       count(*),
       sum(size),
       min(created_at),
       max(updated_at)
from torrent_files
group by info_hash
on duplicate key update paths       = values(paths),
                        sizes       = values(sizes),
                        files_count = values(files_count),
                        total_size  = values(total_size),
                        updated_at  = values(updated_at);
-- +goose StatementEnd

-- +goose StatementBegin
drop table if exists torrent_files;
-- +goose StatementEnd
