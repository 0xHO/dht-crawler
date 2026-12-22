package model

import (
	"strings"
	"testing"

	"github.com/DATA-DOG/go-sqlmock"
	"gorm.io/driver/mysql"
	"gorm.io/gorm"
)

// TestTorrentInsertIncludesSiteColumns guards the ingest path: the columns
// filled by internal/enrich must be part of the INSERT statement.
func TestTorrentInsertIncludesSiteColumns(t *testing.T) {
	t.Parallel()

	sqlDB, _, err := sqlmock.New()
	if err != nil {
		t.Fatal(err)
	}

	cfg := mysql.Config{Conn: sqlDB, SkipInitializeWithVersion: true}

	db, err := gorm.Open(mysql.New(cfg), &gorm.Config{DryRun: true, SkipDefaultTransaction: true})
	if err != nil {
		t.Fatal(err)
	}

	row := Torrent{
		Name:         "x",
		Category:     NewNullString("Video"),
		Heat:         11,
		QualityFlags: NewNullString("[]"),
	}
	tx := db.Session(&gorm.Session{DryRun: true}).Create(&row)

	if tx.Error != nil {
		t.Fatalf("create: %v", tx.Error)
	}

	sql := tx.Statement.SQL.String()
	t.Logf("sql len=%d", len(sql))

	for _, col := range []string{"category", "heat", "quality_flags"} {
		if !strings.Contains(sql, col) {
			t.Fatalf("insert sql misses %q: %s", col, sql)
		}
	}

	t.Log(sql[:200])
}
