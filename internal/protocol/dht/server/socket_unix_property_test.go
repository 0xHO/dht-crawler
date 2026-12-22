//go:build !windows

package server

import (
	"math/rand"
	"net/netip"
	"reflect"
	"testing"
	"testing/quick"

	"golang.org/x/sys/unix"
)

type addrPortGen netip.AddrPort

func (a addrPortGen) Generate(r *rand.Rand, _ int) reflect.Value {
	var b [16]byte
	_, _ = r.Read(b[:])

	var addr netip.Addr

	switch r.Intn(3) {
	case 0: // plain IPv4
		addr = netip.AddrFrom4([4]byte(b[:4]))
	case 1: // IPv4-mapped IPv6, the shape parsed from the network
		addr = netip.AddrFrom16(netip.AddrFrom4([4]byte(b[:4])).As16())
	default: // arbitrary IPv6
		addr = netip.AddrFrom16(b)
	}

	return reflect.ValueOf(addrPortGen(netip.AddrPortFrom(addr, uint16(r.Intn(65536)))))
}

// TestAddrPortSockaddrFamily pins the invariant behind f236130: the sockaddr
// family must follow the unmapped address, so an IPv4-mapped IPv6 address (the
// usual shape of a parsed DHT endpoint) becomes a SockaddrInet4 and reaches an
// AF_INET socket.
func TestAddrPortSockaddrFamily(t *testing.T) {
	t.Parallel()

	property := func(gen addrPortGen) bool {
		ap := netip.AddrPort(gen)

		got, err := addrPortToSockaddr(ap)
		if err != nil {
			return false
		}

		unmapped := netip.AddrPortFrom(ap.Addr().Unmap(), ap.Port())
		if unmapped.Addr().Is4() {
			if _, ok := got.(*unix.SockaddrInet4); !ok {
				t.Logf("%s converted to %T, want *unix.SockaddrInet4", ap, got)

				return false
			}
		} else if _, ok := got.(*unix.SockaddrInet6); !ok {
			t.Logf("%s converted to %T, want *unix.SockaddrInet6", ap, got)

			return false
		}

		back, err := sockaddrToAddrPort(got)
		if err != nil {
			return false
		}

		if back != unmapped {
			t.Logf("%s round-tripped to %s, want %s", ap, back, unmapped)

			return false
		}

		return true
	}

	if err := quick.Check(property, &quick.Config{MaxCount: 1000}); err != nil {
		t.Error(err)
	}
}

func TestAddrPortToSockaddrRejectsInvalid(t *testing.T) {
	t.Parallel()

	if _, err := addrPortToSockaddr(netip.AddrPortFrom(netip.Addr{}, 1)); err == nil {
		t.Fatal("zero address accepted")
	}
}
