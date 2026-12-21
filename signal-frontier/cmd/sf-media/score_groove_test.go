package main

import (
	"math"
	"math/bits"
	"reflect"
	"testing"
)

// Composition intent is explicit, rather than one beat reused for every
// game state. Test masks and gains as authoring contract, not perceived quality.
func TestOriginalScoreGrooveProfiles(t *testing.T) {
	if len(scoreGrooves) != len(scoreProfiles) { t.Fatal("missing or orphan score groove") }
	seen := map[scoreGroove]bool{}
	for _, p := range scoreProfiles {
		g, ok := scoreGrooves[p.name]
		if !ok || seen[g] { t.Fatalf("missing/duplicate groove for %s", p.name) }
		seen[g] = true
		if !scoreStep(g.bass, 0) || !scoreStep(g.kick, 0) ||
			g.stabs == 0 || g.snare == 0 || g.hat == 0 {
			t.Fatalf("incomplete arrangement for %s", p.name)
		}
		if g.drums <= 0 || g.drums > 1 || g.plucks <= 0 || g.plucks > 1 ||
			g.echo <= 0 || g.echo > 1 {
			t.Fatalf("unsafe arrangement gain for %s", p.name)
		}
	}
	tactical, intercept := scoreGrooves["gmtactic1"], scoreGrooves["gminter"]
	hits := func(g scoreGroove) int {
		return bits.OnesCount16(g.kick)+bits.OnesCount16(g.snare)+bits.OnesCount16(g.hat)
	}
	if hits(tactical) >= hits(intercept) || tactical.drums >= intercept.drums ||
		bits.OnesCount16(tactical.bass) >= bits.OnesCount16(intercept.bass) {
		t.Fatal("tactical music must leave more room for combat cues than interception")
	}
}

func TestOriginalScoreSynthesizedPercussion(t *testing.T) {
	const n = 2048
	const prefix = 16
	var previous []float64
	for kind:=0; kind<3; kind++ {
		a,b := make([]float64,n+2*prefix),make([]float64,n+2*prefix)
		scoreHit(a,prefix,n,kind,.074)
		scoreHit(b,prefix,n,kind,.074)
		if !reflect.DeepEqual(a,b) { t.Fatalf("nondeterministic percussion %d",kind) }
		if a[prefix] != 0 || a[prefix+n-1] != 0 {
			t.Fatalf("nonzero percussion endpoints for %d",kind)
		}
		var peak,maxStep float64
		for i,v:=range a {
			if math.IsInf(v,0) || math.IsNaN(v) || (i<prefix || i>=prefix+n) && v!=0 {
				t.Fatalf("invalid sample for %d at %d",kind,i)
			}
			peak=math.Max(peak,math.Abs(v))
			if i>0 { maxStep=math.Max(maxStep,math.Abs(v-a[i-1])) }
		}
		if peak < .003 || peak > .074 || maxStep > .09 {
			t.Fatalf("percussion %d peak=%f maxStep=%f",kind,peak,maxStep)
		}
		if previous != nil && reflect.DeepEqual(a,previous) {
			t.Fatal("duplicate percussion voice")
		}
		previous=a
	}
}
