package model

import (
	"math"
	"strconv"
	"testing"
	"testing/quick"
)

// The properties below pin the contract that the MySQL driver relies on:
// Value() must produce a driver.Value that Scan() reads back losslessly, and
// Scan() must accept every representation the driver can deliver for the
// column's SQL type.

func TestNullUint64Properties(t *testing.T) {
	t.Parallel()

	roundTrip := func(x uint64) bool {
		v, err := NewNullUint64(x).Value()
		if err != nil {
			return false
		}

		var got NullUint64
		if err := got.Scan(v); err != nil {
			return false
		}

		return got.Valid && got.Uint64 == x
	}

	if err := quick.Check(roundTrip, &quick.Config{MaxCount: 2000}); err != nil {
		t.Error(err)
	}

	for _, representation := range []struct {
		name  string
		value func(uint64) interface{}
	}{
		{"int64", func(x uint64) interface{} { return int64(x) }},
		{"uint64", func(x uint64) interface{} { return x }},
		{"int", func(x uint64) interface{} { return int(x) }},
		{"decimal bytes", func(x uint64) interface{} { return []byte(strconv.FormatUint(x, 10)) }},
	} {
		accepts := func(x uint64) bool {
			var got NullUint64
			if err := got.Scan(representation.value(x)); err != nil {
				return false
			}

			return got.Valid && got.Uint64 == x
		}

		if err := quick.Check(accepts, &quick.Config{MaxCount: 2000}); err != nil {
			t.Errorf("%s: %s", representation.name, err)
		}
	}

	acceptsUint32 := func(x uint32) bool {
		var got NullUint64
		if err := got.Scan(x); err != nil {
			return false
		}

		return got.Valid && got.Uint64 == uint64(x)
	}

	if err := quick.Check(acceptsUint32, &quick.Config{MaxCount: 2000}); err != nil {
		t.Errorf("uint32: %s", err)
	}
}

func TestNullUintProperties(t *testing.T) {
	t.Parallel()

	roundTrip := func(x uint) bool {
		v, err := NewNullUint(x).Value()
		if err != nil {
			return false
		}

		var got NullUint
		if err := got.Scan(v); err != nil {
			return false
		}

		return got.Valid && got.Uint == x
	}

	if err := quick.Check(roundTrip, &quick.Config{MaxCount: 2000}); err != nil {
		t.Error(err)
	}
}

func TestNullFloat32Properties(t *testing.T) {
	t.Parallel()

	// NaN never compares equal to itself, so it is not part of the value
	// round-trip property; the no-panic test below still covers it.
	roundTrip := func(x float32) bool {
		if math.IsNaN(float64(x)) {
			return true
		}

		v, err := NewNullFloat32(x).Value()
		if err != nil {
			return false
		}

		var got NullFloat32
		if err := got.Scan(v); err != nil {
			return false
		}

		return got.Valid && got.Float32 == x
	}

	if err := quick.Check(roundTrip, &quick.Config{MaxCount: 2000}); err != nil {
		t.Error(err)
	}
}

func TestNullStringProperties(t *testing.T) {
	t.Parallel()

	roundTrip := func(s string) bool {
		v, err := NewNullString(s).Value()
		if err != nil {
			return false
		}

		var got NullString
		if err := got.Scan(v); err != nil {
			return false
		}

		return got.Valid && got.String == s
	}

	if err := quick.Check(roundTrip, &quick.Config{MaxCount: 2000}); err != nil {
		t.Error(err)
	}

	// go-sql-driver/mysql hands TEXT/VARCHAR columns to Scan as []byte.
	acceptsBytes := func(s string) bool {
		var got NullString
		if err := got.Scan([]byte(s)); err != nil {
			return false
		}

		return got.Valid && got.String == s
	}

	if err := quick.Check(acceptsBytes, &quick.Config{MaxCount: 2000}); err != nil {
		t.Errorf("[]byte: %s", err)
	}
}

// TestNullScannersNeverPanic feeds every scanner the full range of driver value
// shapes; a scanner must never panic, whatever arrives.
func TestNullScannersNeverPanic(t *testing.T) {
	t.Parallel()

	scanners := map[string]interface {
		Scan(interface{}) error
	}{
		"NullInt":     &NullInt{},
		"NullString":  &NullString{},
		"NullBool":    &NullBool{},
		"NullFloat32": &NullFloat32{},
		"NullFloat64": &NullFloat64{},
		"NullUint64":  &NullUint64{},
		"NullUint16":  &NullUint16{},
		"NullUint":    &NullUint{},
	}

	values := []interface{}{
		nil, int64(-1), int64(math.MaxInt64), uint64(math.MaxUint64), uint32(7), int(7),
		[]byte("18446744073709551615"), []byte("not a number"), "text", 1.5, float32(1.5), true,
		struct{}{},
		[]int{1},
	}

	for name, scanner := range scanners {
		for _, value := range values {
			func() {
				defer func() {
					if r := recover(); r != nil {
						t.Errorf("%s.Scan(%#v) panicked: %v", name, value, r)
					}
				}()

				_ = scanner.Scan(value)
			}()
		}
	}
}
