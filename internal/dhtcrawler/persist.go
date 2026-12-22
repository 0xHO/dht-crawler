package dhtcrawler

import (
	"context"
	"database/sql"
	"database/sql/driver"
	"encoding/json"
	"fmt"
	"sort"
	"strings"
	"time"

	"github.com/0xHO/dhtcrawler/internal/database/dao"
	"github.com/0xHO/dhtcrawler/internal/enrich"
	"github.com/0xHO/dhtcrawler/internal/model"
	"github.com/0xHO/dhtcrawler/internal/protocol"
	"github.com/0xHO/dhtcrawler/internal/protocol/metainfo"
	"github.com/prometheus/client_golang/prometheus"
	"gorm.io/gorm/clause"
)

// runPersistTorrents waits on the persistTorrents channel, and persists torrents to the database in batches.
// After persisting each batch it will publish a message to the classifier,
// and forward the hash on the scrape channel to attempt finding the seeders/leechers.
// tagLink is one tag of one torrent, written together with the torrent row.
type tagLink struct{ hash, name, group string }

func (c *crawler) runPersistTorrents(ctx context.Context) {
	for {
		select {
		case <-ctx.Done():
			return
		case is := <-c.persistTorrents.Out():
			torrentsToPersist := make([]*model.Torrent, 0, len(is))

			var torrentFileListsToPersist []*model.TorrentFileList

			var torrentPiecesToPersist []*model.TorrentPieces

			// tag rows for the batch: {info_hash hex, tag name, tag group}
			var tagLinks []tagLink

			hashMap := make(map[protocol.ID]infoHashWithMetaInfo, len(is))

			for _, i := range is {
				if _, ok := hashMap[i.infoHash]; ok {
					continue
				}

				hashMap[i.infoHash] = i

				if t, fileList, err := createTorrentModel(
					i.infoHash, i.metaInfo, c.savePieces, c.saveFilesThreshold); err != nil {
					c.logger.Errorf("error creating torrent model: %s", err.Error())
				} else {
					if fileList != nil {
						torrentFileListsToPersist = append(torrentFileListsToPersist, fileList)
					}

					t.Files = nil
					// The per-source row was merged into torrents (migration 00016),
					// so torrents_torrent_sources is no longer written here.
					t.Sources = nil
					if c.savePieces {
						pc := t.Pieces
						torrentPiecesToPersist = append(torrentPiecesToPersist, &pc)
						t.Pieces = model.TorrentPieces{}
					}

					for _, tag := range enrich.Tags(t.Name, extensionOf(t.Name), 0, 0, 0) {
						tagLinks = append(tagLinks, tagLink{
							hash:  i.infoHash.String(),
							name:  tag,
							group: enrich.TagGroup(tag),
						})
					}

					torrentsToPersist = append(torrentsToPersist, &t)
				}
			}

			if persistErr := c.dao.Transaction(func(tx *dao.Query) error {
				// gorm.io/gen rejects clause expressions in an OnConflict assignment, so the
				// counters are bumped with a plain UPDATE after the upsert instead.
				if err := tx.WithContext(ctx).Torrent.Clauses(clause.OnConflict{
					Columns: []clause.Column{{Name: string(c.dao.Torrent.InfoHash.ColumnName())}},
					DoUpdates: clause.AssignmentColumns([]string{
						string(c.dao.Torrent.Name.ColumnName()),
						string(c.dao.Torrent.FilesStatus.ColumnName()),
						string(c.dao.Torrent.FilesCount.ColumnName()),
						string(c.dao.Torrent.UpdatedAt.ColumnName()),
						string(c.dao.Torrent.LastSeenAt.ColumnName()),
						string(c.dao.Torrent.Category.ColumnName()),
						string(c.dao.Torrent.Heat.ColumnName()),
						string(c.dao.Torrent.QualityFlags.ColumnName()),
					}),
				}).CreateInBatches(torrentsToPersist, 100); err != nil {
					return err
				}
				if len(torrentsToPersist) > 0 {
					hashes := make([]driver.Valuer, 0, len(torrentsToPersist))
					for _, row := range torrentsToPersist {
						hashes = append(hashes, row.InfoHash)
					}
					if _, err := tx.Torrent.WithContext(ctx).
						Where(tx.Torrent.InfoHash.In(hashes...)).
						UpdateSimple(
							tx.Torrent.DiscoveryCount.Add(1),
							tx.Torrent.LastSeenAt.Value(sql.NullTime{Time: time.Now(), Valid: true}),
						); err != nil {
						return err
					}
				}
				if err := persistTags(ctx, tx, tagLinks); err != nil {
					return err
				}
				if len(torrentFileListsToPersist) > 0 {
					if err := tx.TorrentFile.UnderlyingDB().WithContext(ctx).
						Table(model.TableNameTorrentFileList).
						Clauses(clause.OnConflict{
							DoNothing: true,
						}).CreateInBatches(torrentFileListsToPersist, 100).Error; err != nil {
						return err
					}
				}
				if c.savePieces {
					if err := tx.WithContext(ctx).TorrentPieces.Clauses(clause.OnConflict{
						DoNothing: true,
					}).CreateInBatches(torrentPiecesToPersist, 10); err != nil {
						return err
					}
				}
				return nil
			}); persistErr != nil {
				c.logger.Errorf("error persisting torrents: %s", persistErr)
			} else {
				c.persistedTotal.With(prometheus.Labels{"entity": "Torrent"}).Add(float64(len(torrentsToPersist)))
				c.logger.Debugw("persisted torrents", "count", len(torrentsToPersist))

				for _, i := range hashMap {
					select {
					case <-ctx.Done():
						return
					case c.scrape.In() <- i.nodeHasPeersForHash:
						continue
					}
				}
			}
		}
	}
}

func createTorrentModel(
	hash protocol.ID,
	info metainfo.Info,
	savePieces bool,
	saveFilesThreshold uint,
) (model.Torrent, *model.TorrentFileList, error) {
	name := info.BestName()

	private := false
	if info.Private != nil {
		private = *info.Private
	}

	var filesCount model.NullUint

	filesStatus := model.FilesStatusSingle
	if len(info.Files) > 0 {
		filesStatus = model.FilesStatusMulti
		filesCount = model.NewNullUint(uint(len(info.Files)))
	} else {
		// A single file torrent has no files list in the meta info, but it still has one file.
		filesCount = model.NewNullUint(1)
	}

	var fileList *model.TorrentFileList

	// Sort the files by size, largest first, so that the files kept below the threshold
	// are the most significant ones. The original slice is left untouched.
	sortedFiles := make([]metainfo.FileInfo, len(info.Files))
	copy(sortedFiles, info.Files)
	sort.SliceStable(sortedFiles, func(i, j int) bool {
		return sortedFiles[i].Length > sortedFiles[j].Length
	})

	paths := make([]string, 0, min(int(saveFilesThreshold), len(sortedFiles)))
	sizes := make([]uint, 0, min(int(saveFilesThreshold), len(sortedFiles)))

	for i, file := range sortedFiles {
		if i >= int(saveFilesThreshold) {
			filesStatus = model.FilesStatusOverThreshold
			break
		}

		paths = append(paths, file.DisplayPath(&info))
		sizes = append(sizes, uint(file.Length))
	}

	// Derive the site fields here so a freshly crawled torrent is stored
	// already categorised and scored.
	now := time.Now()
	category := enrich.Category(name, "", paths, 0, 0)
	qualityFlags, flagErr := json.Marshal(enrich.QualityFlags(int(filesCount.Uint), paths))

	if flagErr != nil {
		qualityFlags = []byte("[]")
	}

	if len(paths) > 0 {
		packed := model.PackTorrentFileList(hash, paths, sizes)
		fileList = &packed
	}

	var pieces model.TorrentPieces
	if savePieces {
		pieces = model.TorrentPieces{
			InfoHash:    hash,
			PieceLength: info.PieceLength,
			Pieces:      info.Pieces,
		}
	}

	return model.Torrent{
		InfoHash:         hash,
		Name:             name,
		Size:             uint(info.TotalLength()),
		Private:          private,
		Pieces:           pieces,
		FilesStatus:      filesStatus,
		FilesCount:       filesCount,
		DiscoveryCount:   1,
		LastSeenAt:       sql.NullTime{Time: time.Now(), Valid: true},
		ObservationCount: 1,
		Category:         model.NewNullString(category),
		Heat:             enrich.Heat(1, now),
		QualityFlags:     model.NewNullString(string(qualityFlags)),
	}, fileList, nil
}

// runPersistSources waits on the persistSources channel for scraped torrents,
// and stores the observed seeders / leechers / observation counter on the
// torrent row itself (torrents_torrent_sources was merged into torrents by
// migration 00016).
func (c *crawler) runPersistSources(ctx context.Context) {
	for {
		select {
		case <-ctx.Done():
			return
		case scrapes := <-c.persistSources.Out():
			hashSet := make(map[protocol.ID]struct{}, len(scrapes))

			seen := make([]infoHashWithScrape, 0, len(scrapes))

			for _, s := range scrapes {
				if _, ok := hashSet[s.infoHash]; ok {
					continue
				}

				hashSet[s.infoHash] = struct{}{}

				seen = append(seen, s)
			}

			// One UPDATE per hash: the values differ per row, and an INSERT ...
			// ON DUPLICATE KEY UPDATE would still have to satisfy the NOT NULL
			// columns of a fresh torrent row, which a scrape does not know.
			persistErr := c.dao.Transaction(func(tx *dao.Query) error {
				for _, s := range seen {
					seeders := uint(s.bfsd.ApproximatedSize())
					leechers := uint(s.bfpe.ApproximatedSize())
					now := time.Now()

					if _, err := tx.Torrent.WithContext(ctx).Where(
						tx.Torrent.InfoHash.Eq(s.infoHash),
					).Updates(map[string]interface{}{
						string(tx.Torrent.Seeders.ColumnName()):    seeders,
						string(tx.Torrent.Leechers.ColumnName()):   leechers,
						string(tx.Torrent.UpdatedAt.ColumnName()):  now,
						string(tx.Torrent.LastSeenAt.ColumnName()): now,
					}); err != nil {
						return err
					}
					if _, err := tx.Torrent.WithContext(ctx).Where(
						tx.Torrent.InfoHash.Eq(s.infoHash),
					).UpdateSimple(tx.Torrent.ObservationCount.Add(1)); err != nil {
						return err
					}

				}
				return nil
			})
			if persistErr != nil {
				c.logger.Errorf("error persisting torrent observations: %s", persistErr.Error())
			} else {
				c.persistedTotal.With(prometheus.Labels{"entity": "TorrentObservation"}).Add(float64(len(seen)))
				c.logger.Debugw("persisted torrent observations", "count", len(seen))
			}
		}
	}
}

// extensionOf returns the lowercase extension of a file name.
func extensionOf(name string) string {
	return enrich.Extension(name)
}

// persistTags stores the tags of a freshly crawled batch.  The dictionary row
// is inserted if the tag is new, the link row is inserted or kept.
func persistTags(ctx context.Context, tx *dao.Query, links []tagLink) error {
	if len(links) == 0 {
		return nil
	}

	dict := make(map[string]string, len(links))
	linkValues := make([]string, 0, len(links))
	for _, l := range links {
		dict[l.name] = l.group
		linkValues = append(linkValues,
			fmt.Sprintf("(UNHEX('%s'),'%s','machine',100,NOW(6),NOW(6))", l.hash, l.name))
	}

	dictValues := make([]string, 0, len(dict))

	localizedValues := make([]string, 0, len(dict)*len(enrich.Locales))
	for name, group := range dict {
		dictValues = append(dictValues, fmt.Sprintf(
			"('%s','%s','%s','%s','active',0,NOW(6),NOW(6))",
			name, name, enrich.DisplayName(name), group))
		// The tag entity is translated together with the tag: an unknown tag
		// simply has no translation and the site falls back to the slug.
		for locale, localized := range enrich.Translations(name) {
			localizedValues = append(localizedValues, fmt.Sprintf(
				"('%s','%s','%s')", name, locale, localized))
		}
	}

	sql := "INSERT IGNORE INTO tags " +
		"(name, slug, display_name, tag_group, status, tag_count, created_at, updated_at) VALUES " +
		strings.Join(dictValues, ",") + ";" +
		"INSERT INTO torrent_tags " +
		"(info_hash, tag_name, source, confidence, created_at, updated_at) VALUES " +
		strings.Join(linkValues, ",") +
		" ON DUPLICATE KEY UPDATE updated_at = VALUES(updated_at);"
	if len(localizedValues) > 0 {
		sql += "INSERT IGNORE INTO tag_localizations (tag_slug, locale, display_name) VALUES " +
			strings.Join(localizedValues, ",") + ";"
	}

	return tx.Torrent.WithContext(ctx).UnderlyingDB().Exec(sql).Error
}
