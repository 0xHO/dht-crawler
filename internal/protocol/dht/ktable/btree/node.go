package btree

type baseNode struct {
	origin NodeID
	bit    Bit
	path   Bits
}

func (n baseNode) N() int {
	return len(n.origin) * 8
}

type rootNode struct {
	baseNode
	k                int
	node             iNode
	splittingEnabled bool
	bucketCounts     map[int]int
}

func New(origin NodeID, k int, splittingEnabled bool) Btree {
	return &rootNode{
		baseNode: baseNode{
			origin: origin,
		},
		node: emptyNode{
			baseNode: baseNode{
				origin: origin,
				path:   []Bit{},
			},
		},
		k:                k,
		splittingEnabled: splittingEnabled,
		bucketCounts:     make(map[int]int, len(origin)*8),
	}
}

func (n *rootNode) Has(id NodeID) bool {
	return n.node.has(id.MustXor(n.origin))
}

func (n *rootNode) Put(id NodeID) PutResult {
	if id.Equals(n.origin) {
		return PutRejected
	}

	xor := id.MustXor(n.origin)
	if n.node.has(xor) {
		return PutAlreadyExists
	}
	// first check if we have a "bucket" with capacity
	if n.getBucketCount(xor) >= n.k {
		// then if "splitting" is enabled, check if we have fewer than k nodes closer to the origin
		if !n.splittingEnabled || n.node.countCloserThanSubpath(xor, 0) >= n.k {
			return PutRejected
		}
	}

	newNode, result := n.node.put(xor)
	if result == PutAccepted {
		n.node = newNode
		n.putBucketCount(xor)
	}

	return result
}

func (n *rootNode) putBucketCount(xor NodeID) {
	bucket := xor.LeadingZeros()
	if _, ok := n.bucketCounts[bucket]; !ok {
		n.bucketCounts[bucket] = 0
	}

	n.bucketCounts[bucket]++
}

func (n *rootNode) dropBucketCount(xor NodeID) {
	bucket := xor.LeadingZeros()
	n.bucketCounts[bucket]--
}

func (n *rootNode) getBucketCount(xor NodeID) int {
	bucket := xor.LeadingZeros()
	return n.bucketCounts[bucket]
}

func (n *rootNode) Drop(id NodeID) bool {
	xor := id.MustXor(n.origin)

	newNode, ok := n.node.drop(xor)
	if ok {
		n.node = newNode
		n.dropBucketCount(xor)
	}

	return ok
}

func (n *rootNode) furthest(thresholdXor NodeID) (NodeID, bool) {
	xor, ok := n.node.furthestXor()
	if ok {
		if xor.Bits().Cmp(thresholdXor.Bits()) <= 0 {
			return nil, false
		}

		return xor.MustXor(n.origin), true
	}

	return nil, false
}

func (n *rootNode) Count() int {
	return n.node.count()
}

func (n *rootNode) countCloserThan(id NodeID) int {
	return n.node.countCloserThanSubpath(id, 0)
}

func (n *rootNode) Closest(id NodeID, count int) []NodeID {
	xors := n.node.xorsClosestToSubpath(id.MustXor(n.origin), 0, count)
	ids := make([]NodeID, len(xors))

	for i, xor := range xors {
		ids[i] = xor.MustXor(n.origin)
	}

	return ids
}

type iNode interface {
	has(NodeID) bool
	put(NodeID) (iNode, PutResult)
	drop(NodeID) (iNode, bool)
	furthestXor() (NodeID, bool)
	allXors() []NodeID
	any() bool
	count() int
	countCloserThanSubpath(NodeID, int) int
	countAtSubpath(NodeID, int) int
	xorsClosestToSubpath(NodeID, int, int) []NodeID
}

type emptyNode struct {
	baseNode
}

func (emptyNode) has(NodeID) bool {
	return false
}

func (n emptyNode) put(xor NodeID) (iNode, PutResult) {
	return leafNode{
		baseNode: n.baseNode,
		xor:      xor,
	}, PutAccepted
}

func (n emptyNode) drop(NodeID) (iNode, bool) {
	return n, false
}

func (emptyNode) furthestXor() (NodeID, bool) {
	return nil, false
}

func (emptyNode) allXors() []NodeID {
	return nil
}

func (emptyNode) any() bool {
	return false
}

func (emptyNode) count() int {
	return 0
}

func (emptyNode) countCloserThanSubpath(NodeID, int) int {
	return 0
}

func (emptyNode) countAtSubpath(NodeID, int) int {
	return 0
}

func (emptyNode) xorsClosestToSubpath(NodeID, int, int) []NodeID {
	return nil
}

type leafNode struct {
	baseNode
	xor NodeID
}

func (n leafNode) has(xor NodeID) bool {
	return n.xor.Equals(xor)
}

func (n leafNode) put(xor NodeID) (iNode, PutResult) {
	if n.xor.Equals(xor) {
		return n, PutAlreadyExists
	}
	// unlike the emptyNode and leafNode,
	// the branchNode is initialized as a pointer as it may have many thousands of descendents
	initNode := &branchNode{
		baseNode: n.baseNode,
		branches: map[Bit]iNode{
			Bit0: emptyNode{
				baseNode: baseNode{
					origin: n.origin,
					bit:    Bit0,
					path:   appendToPath(n.path, Bit0),
				},
			},
			Bit1: emptyNode{
				baseNode: baseNode{
					origin: n.origin,
					bit:    Bit1,
					path:   appendToPath(n.path, Bit1),
				},
			},
		},
		counts: map[Bit]int{
			false: 0,
			true:  0,
		},
	}

	newNode, existingPutResult := initNode.put(n.xor)
	if existingPutResult != PutAccepted {
		panic("unexpected PutResult")
	}

	return newNode.put(xor)
}

func (n leafNode) drop(xor NodeID) (iNode, bool) {
	if n.xor.Equals(xor) {
		return emptyNode{
			baseNode: n.baseNode,
		}, true
	}

	return n, false
}

func (n leafNode) furthestXor() (NodeID, bool) {
	return n.xor, true
}

func (n leafNode) allXors() []NodeID {
	return []NodeID{n.xor}
}

func (leafNode) any() bool {
	return true
}

func (leafNode) count() int {
	return 1
}

func (n leafNode) countCloserThanSubpath(id NodeID, depth int) int {
	for i := depth; i < len(id)*8; i++ {
		if id.GetBit(i) && !n.xor.GetBit(i-depth+len(n.path)) {
			return 0
		}
	}

	return 1
}

func (n leafNode) countAtSubpath(id NodeID, depth int) int {
	for i := depth; i < len(id)*8; i++ {
		if n.xor.GetBit(i-depth+len(n.path)) != id.GetBit(i) {
			return 0
		}
	}

	return 1
}

func (n leafNode) xorsClosestToSubpath(_ NodeID, _ int, count int) []NodeID {
	if count < 1 {
		return nil
	}

	return []NodeID{n.xor}
}

type branchNode struct {
	baseNode
	branches map[Bit]iNode
	counts   map[Bit]int
}

func (n branchNode) has(xor NodeID) bool {
	return n.branches[xor.GetBit(len(n.path))].has(xor)
}

func (n branchNode) put(xor NodeID) (iNode, PutResult) {
	bit := xor.GetBit(len(n.path))
	branch := n.branches[bit]

	newBranch, result := branch.put(xor)
	if result == PutAccepted {
		n.branches[bit] = newBranch
		n.counts[bit] = newBranch.count()
	}

	return n, result
}

func (n branchNode) drop(xor NodeID) (iNode, bool) {
	bit := xor.GetBit(len(n.path))
	branch := n.branches[bit]

	newBranch, ok := branch.drop(xor)
	if ok {
		newCount := newBranch.count()
		if newCount == 0 {
			if n.counts[!bit] == 0 {
				return emptyNode{baseNode: n.baseNode}, true
			}

			if n.counts[!bit] == 1 {
				allXors := n.branches[!bit].allXors()
				if len(allXors) != 1 {
					panic("unexpected condition")
				}

				return leafNode{
					baseNode: n.baseNode,
					xor:      allXors[0],
				}, true
			}
		}

		n.branches[bit] = newBranch
		n.counts[bit] = newCount
	}

	return n, ok
}

func (n branchNode) furthestXor() (NodeID, bool) {
	xor, ok := n.branches[Bit1].furthestXor()
	if ok {
		return xor, true
	}

	return n.branches[Bit0].furthestXor()
}

func (n branchNode) allXors() []NodeID {
	xors := make([]NodeID, 0, n.counts[Bit0]+n.counts[Bit1])
	xors = append(xors, n.branches[Bit0].allXors()...)
	xors = append(xors, n.branches[Bit1].allXors()...)

	return xors
}

func (n branchNode) any() bool {
	return n.branches[Bit0].any() || n.branches[Bit1].any()
}

func (n branchNode) count() int {
	return n.counts[Bit0] + n.counts[Bit1]
}

func (n branchNode) countCloserThanSubpath(id NodeID, depth int) int {
	if depth >= len(id)*8 {
		return 0
	}

	if depth == len(id)*8-1 {
		if !id.GetBit(depth) {
			return n.counts[Bit0]
		}

		return n.counts[Bit0] + n.counts[Bit1]
	}

	if !id.GetBit(depth) {
		return n.branches[Bit0].countCloserThanSubpath(id, depth+1)
	}

	return n.counts[Bit0] + n.branches[Bit1].countCloserThanSubpath(id, depth+1)
}

func (n branchNode) countAtSubpath(id NodeID, depth int) int {
	if depth >= len(id)*8 {
		return n.count()
	}

	return n.branches[id.GetBit(depth)].countAtSubpath(id, depth+1)
}

func (n branchNode) xorsClosestToSubpath(id NodeID, depth int, count int) []NodeID {
	bit := Bit0
	if depth < len(id)*8 {
		bit = id.GetBit(depth)
	}

	closest := n.branches[bit].xorsClosestToSubpath(id, depth+1, count)
	if len(closest) < count {
		// Even in the less-preferred branch the remaining target bits still
		// decide which node is nearer, so keep passing the path instead of
		// assuming all-zero bits.
		closest = append(closest, n.branches[!bit].xorsClosestToSubpath(id, depth+1, count-len(closest))...)
	}

	return closest
}
