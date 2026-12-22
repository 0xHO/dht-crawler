package dht

import (
	"net"
	"testing"

	"github.com/0xHO/dhtcrawler/internal/protocol"
	"github.com/anacrolix/torrent/bencode"
)

// benchmarkReturnMsg builds a representative get_peers response: eight IPv4
// nodes, a token and one peer value.
func benchmarkReturnMsg() Msg {
	nodes := make(CompactIPv4NodeInfo, 8)
	for i := range nodes {
		nodes[i] = NodeInfo{
			ID:   protocol.RandomNodeID(),
			Addr: NodeAddr{IP: net.IPv4(10, 0, 0, byte(i+1)), Port: 6881 + i},
		}
	}

	token := "aabbccddeeff0011"

	return Msg{
		T: "aa",
		Y: YResponse,
		R: &Return{
			ID:     protocol.RandomNodeID(),
			Nodes:  nodes,
			Token:  &token,
			Values: []NodeAddr{{IP: net.IPv4(192, 168, 1, 10), Port: 51413}},
		},
	}
}

func BenchmarkMarshalMsg(b *testing.B) {
	m := benchmarkReturnMsg()

	b.ReportAllocs()
	b.ResetTimer()

	for range b.N {
		if _, err := bencode.Marshal(m); err != nil {
			b.Fatalf("marshal: %s", err)
		}
	}
}

func BenchmarkUnmarshalMsg(b *testing.B) {
	data, err := bencode.Marshal(benchmarkReturnMsg())
	if err != nil {
		b.Fatalf("marshal fixture: %s", err)
	}

	b.ReportAllocs()
	b.ResetTimer()

	for range b.N {
		var m Msg
		if err := bencode.Unmarshal(data, &m); err != nil {
			b.Fatalf("unmarshal: %s", err)
		}
	}
}
