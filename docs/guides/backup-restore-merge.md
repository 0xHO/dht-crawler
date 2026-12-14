# Backup, Restore & Merge

It's a good idea to take periodic backups of the **DHTCrawler** database. A system crash might corrupt the database, in which case MySQL may refuse to start, or start with the InnoDB tables in an inconsistent state.

Perhaps you'd like to move your **DHTCrawler** installation to a new server, or you'd like to merge the data from two **DHTCrawler** installations.

This tutorial will show you how to backup, restore and merge **DHTCrawler** databases.

> **Pre-requisites**
>
> - [x] You'll need to have `mysqldump` and `mysql` installed. These are part of the MySQL client package. Use Google to find out how to install these tools on your operating system.

## Taking a backup

> **Warning**
>
> If you intend to import your backup to another **DHTCrawler** instance, you should ensure the other instance is the same version. If the other instance is already a higher version, you'll need to upgrade the instance you're backing up from before taking a backup.

The following command will take a backup of the critical **DHTCrawler** data and save it to a file named `export.sql`. (note this is not a full backup of the database which would include creation of tables, indexes etc.). By exporting with the `--data-only` flag the resulting file can be imported into a new or existing installation, after **DHTCrawler** has run its migrations to set up the database and tables.

Please refer to [the `mysqldump` documentation](https://dev.mysql.com/doc/refman/8.0/en/mysqldump.html) and ensure to specify the correct values (e.g. `host`, `user` and `password`) for the source database.

```sh
mysqldump \
        --complete-insert \
        --no-create-info \
        --skip-extended-insert \
        --replace \
        --skip-triggers \
        --host=localhost \
        --user=dhtcrawler \
        --password \
        dhtcrawler \
        metadata_sources \
        content \
        content_attributes \
        content_collections \
        content_collections_content \
        torrent_sources \
        torrents \
        torrent_file_lists \
        torrent_hints \
        torrent_contents \
        torrent_tags \
        torrents_torrent_sources \
        key_values \
        classification_specs \
        classification_runs \
        torrent_classifications \
        torrent_classification_evidence \
        torrent_quarantines \
        torrent_external_refs \
        work_metadata \
        > backup.sql
```

> **Note**
>
> This list covers crawl results plus classification/enrichment data. The crawl working-state tables `torrent_pieces`, `bloom_filters` and `queue_jobs` are omitted; add them if you need an exact copy of the database.
>
> `--replace` emits `REPLACE INTO` statements, so that a backup can be restored into a database that already contains data without failing on duplicate primary keys. `--skip-extended-insert` writes one row per `INSERT` statement, which keeps the file readable and makes a partial restore easier.

## Restoring a backup, or merging into another **DHTCrawler** instance

First, ensure you have a target **DHTCrawler** instance up and running, _of the same version from which the backup was taken_.

The following command will import the backup file into the target database, merging the data with any existing data.

Please refer to [the `mysql` documentation](https://dev.mysql.com/doc/refman/8.0/en/mysql.html) and ensure to specify the correct values (e.g. `host`, `user` and `password`) for the target database.

```sh
mysql --host=localhost --user=dhtcrawler --password dhtcrawler < backup.sql
```
