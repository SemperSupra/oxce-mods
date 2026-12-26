package main

// Original Signal Frontier score experiment. The four arrangements are
// authored note sequences, not a resampling of the old two-second tone.
// Keep stock WAV paths, mono PCM16 and 22050 Hz. Per-note attack/release
// and a bounded master fade avoid discontinuities at note/loop boundaries.
// Source and native signal qualification are distinct from listening approval.
// Revision: roles have distinct original orchestration, not a common oscillator
// bank driven by different notes. Each voice remains bounded and band limited.
import (
	"encoding/binary"
	"math"
	"sync"
)

const scoreRate = 22050

type scoreProfile struct {
	name string
	seconds int
	roots [8]int
	chords [8][3]int
	melody [8][4]int // MIDI pitches; 0 means deliberate rest.
	pulse bool
	pad float64
	lead float64
}

// Opening eight four-beat bars; two new authored phrases follow. Deliberate contrasts in rhythm, harmony and register:
// Cairn survey (spacious), interception (urgent), field (sparse tension),
// reserved briefing/resolution (not player base-management) track.
// Track IDs are stock roles; source existence does not prove event playback.
var scoreProfiles = []scoreProfile{
	{"gmgeo1", 96, [8]int{45, 41, 48, 43, 45, 41, 38, 45},
		[8][3]int{{57,60,64},{53,57,60},{60,64,67},{55,59,62},{57,60,64},{53,57,60},{50,53,57},{57,60,64}},
		[8][4]int{{69,0,76,72},{72,0,69,65},{67,72,0,76},{74,0,71,67},{69,76,72,0},{77,72,69,0},{74,0,69,65},{64,67,69,0}}, false, .95, .68},
	{"gminter", 72, [8]int{40,40,43,38,40,45,38,40},
		[8][3]int{{52,55,59},{52,55,58},{55,58,62},{50,53,57},{52,55,59},{57,60,64},{50,53,57},{52,55,59}},
		[8][4]int{{64,71,67,64},{64,70,67,64},{67,74,70,67},{65,62,69,65},{64,71,67,76},{69,72,76,72},{65,69,62,65},{67,64,71,64}}, true, .57, .9},
	{"gmtactic1", 96, [8]int{38,39,38,35,38,42,39,38},
		[8][3]int{{50,53,56},{51,54,58},{50,53,57},{47,50,54},{50,53,56},{54,57,60},{51,54,58},{50,53,57}},
		[8][4]int{{62,0,68,0},{0,63,0,0},{69,0,65,0},{59,0,0,66},{62,0,68,0},{0,66,0,72},{63,0,70,0},{65,0,62,0}}, true, .78, .45},
	{"gmenbase", 96, [8]int{48,43,45,41,48,40,41,48},
		[8][3]int{{60,64,67},{55,59,62},{57,60,64},{53,57,60},{60,64,67},{52,55,59},{53,57,60},{60,64,67}},
		[8][4]int{{72,79,0,76},{74,71,67,0},{69,72,76,0},{77,72,69,0},{72,76,79,76},{71,0,67,64},{65,69,72,0},{76,74,72,0}}, false, .9, .7},
}


const scoreBars = 24

type scorePhrase struct {
	roots [8]int
	chords [8][3]int
	melody [8][4]int
}

// Development and return phrases, independently authored around each cue's
// original harmonic palette. These are not repeated opening bars. The final
// phrase resolves to the opening key without a hard loop splice.
var scoreDevelopment = map[string][2]scorePhrase{
	"gmgeo1": {
		{[8]int{45,48,43,41,38,43,41,45},
		 [8][3]int{{57,64,69},{60,64,67},{55,59,62},{53,60,65},{50,53,57},{55,62,67},{53,57,60},{57,60,64}},
		 [8][4]int{{76,0,81,79},{76,72,0,67},{74,0,79,74},{72,69,65,0},{69,0,74,77},{79,74,0,71},{72,0,65,69},{76,72,69,0}}},
		{[8]int{45,43,41,48,38,41,43,45},
		 [8][3]int{{57,60,64},{55,59,62},{53,57,60},{60,67,72},{50,57,62},{53,57,60},{55,59,62},{57,64,69}},
		 [8][4]int{{69,0,76,72},{74,67,0,71},{72,77,0,65},{67,72,76,0},{74,69,65,0},{69,72,0,77},{74,0,71,67},{69,64,0,0}}},
	},
	"gminter": {
		{[8]int{40,38,43,45,40,43,38,40},
		 [8][3]int{{52,55,59},{50,53,57},{55,58,62},{57,60,64},{52,55,58},{55,59,62},{50,53,57},{52,55,59}},
		 [8][4]int{{76,71,67,64},{69,65,62,65},{74,70,67,70},{76,72,69,72},{70,67,64,70},{71,74,67,71},{69,65,62,69},{76,71,67,64}}},
		{[8]int{40,43,38,40,45,43,38,40},
		 [8][3]int{{52,55,59},{55,58,62},{50,53,57},{52,55,58},{57,60,64},{55,59,62},{50,53,57},{52,55,59}},
		 [8][4]int{{64,71,67,64},{74,67,70,67},{65,69,65,62},{70,64,67,70},{69,76,72,69},{74,71,67,71},{69,62,65,69},{67,71,64,0}}},
	},
	"gmtactic1": {
		{[8]int{39,42,37,35,41,38,43,38},
		 [8][3]int{{51,58,66},{54,61,64},{49,57,62},{47,54,62},{53,60,65},{50,56,63},{55,62,65},{50,57,63}},
		 [8][4]int{{0,66,0,0},{61,0,0,64},{0,57,0,62},{66,0,0,0},{0,65,0,68},{0,0,63,0},{62,0,67,0},{62,0,0,68}}},
		{[8]int{38,39,42,35,39,38,35,38},
		 [8][3]int{{50,53,57},{51,54,58},{54,57,60},{47,50,54},{51,54,58},{50,53,56},{47,50,54},{50,53,57}},
		 [8][4]int{{62,0,0,65},{0,70,0,0},{72,0,66,0},{0,59,0,0},{63,0,0,70},{0,68,0,0},{66,0,59,0},{62,0,0,0}}},
	},
	"gmenbase": {
		{[8]int{45,41,48,43,40,45,41,48},
		 [8][3]int{{57,60,64},{53,57,60},{60,64,67},{55,59,62},{52,55,59},{57,60,64},{53,57,60},{60,64,67}},
		 [8][4]int{{76,72,69,0},{72,77,0,69},{79,76,72,0},{74,71,67,0},{71,67,64,0},{72,76,69,0},{77,72,69,0},{76,79,72,0}}},
		{[8]int{48,40,41,43,45,41,43,48},
		 [8][3]int{{60,64,67},{52,55,59},{53,57,60},{55,59,62},{57,60,64},{53,57,60},{55,59,62},{60,64,67}},
		 [8][4]int{{72,79,76,0},{71,0,64,67},{69,77,72,0},{74,71,67,0},{76,69,72,0},{72,69,65,0},{67,71,74,0},{76,72,0,0}}},
	},
}

// Rhythm is authored as sixteen subdivisions per four-beat phrase (a
// double-time eight-beat groove). All masks are original score data. The
// strategic arrangement can breathe while tactical music leaves room for
// important combat cues. No sampled instruments, recordings or randomness
// from outside the renderer are used.
type scoreGroove struct {
	bass, stabs, kick, snare, hat uint16
	drums, plucks, echo float64
}

var scoreGrooves = map[string]scoreGroove{
	"gmgeo1":    {0x9999, 0x2222, 0x5555, 0x4444, 0xaaaa, .65, .88, .8},
	"gminter":   {0xbbbb, 0x8888, 0x5555, 0x4444, 0xfafa, 1, .80, .35},
	"gmtactic1": {0x1115, 0x0202, 0x0101, 0x4000, 0x2020, .38, .32, .25},
	"gmenbase":  {0x5151, 0x2828, 0x1111, 0x4040, 0x8888, .50, .72, 1},
}

func scoreStep(mask uint16, subdivision int) bool {
	return mask & (uint16(1) << subdivision) != 0
}

// Original synthesized percussion. All voices have a short attack and
// release, fully muted endpoints, bounded gain and deterministic phase/noise.
// The noise state is local and derives only from the fixed sample position.
func scoreHit(mix []float64, start, length, kind int, gain float64) {
	if length < 2 { return }
	phase, smoothNoise := 0.0, 0.0
	noiseState := uint32(start) + uint32(kind+1)*7919
	for i:=0; i<length && start+i<len(mix); i++ {
		t:=float64(i)/scoreRate
		tail:=float64(length-1-i)/scoreRate
		env:=math.Min(1,math.Min(t/.004,tail/.009))
		var v float64
		switch kind {
		case 0: // rounded falling-pitch kick
			v=math.Sin(phase)*math.Exp(-t*23)
			phase+=2*math.Pi*(53+98*math.Exp(-t*35))/scoreRate
		case 1: // brushed backbeat: shaped noise and a resonant body
			noiseState=noiseState*1664525+1013904223
			raw:=float64(noiseState>>16)/32767.5-1
			smoothNoise=.72*smoothNoise+.28*raw
			v=(.58*smoothNoise+.42*math.Sin(2*math.Pi*203*t))*math.Exp(-t*26)
		case 2: // soft metallic hat: inharmonic, band-limited oscillators
			v=(.47*math.Sin(2*math.Pi*1361*t)+.31*math.Sin(2*math.Pi*1877*t)+.22*math.Sin(2*math.Pi*2633*t))*math.Exp(-t*65)
		}
		mix[start+i]+=gain*env*v
	}
}

// Original role-specific synthesis. Each partial is part of the musical
// instrument, with no inaudible side channel or identification watermark.
// Survey is a glassy ensemble, interception a bright modulated analogue
// brass, field a hollow low-density struck/resonant instrument, resolution
// a warm slow reed/organ. Attack/release remains outside the oscillator.
func scoreVoice(role string, kind int, phase, u float64) float64 {
	// Brighter attacks and darker decays sound like voiced instruments,
	// rather than the same sine wave for every sustained or struck note.
	brightness:=math.Exp(-3.2*u)
	if kind==0 { brightness=.60+.40*math.Sin(math.Pi*u) }
	switch role {
	case "gmgeo1":
		// Fifth, octave and gently beating upper partials: open glass choir.
		q:=phase+.26*math.Sin(phase*.013)*(.65+.35*brightness)
		return .34*math.Sin(q)+.20*math.Sin(q*1.5)+.22*math.Sin(q*2.003)+.14*brightness*math.Sin(q*3.007)+.10*math.Sin(q*.996)
	case "gminter":
		// Controlled FM and brassy fourth harmonic for kinetic clarity.
		q:=phase+1.15*brightness*math.Sin(phase*1.5)+.22*math.Sin(phase*.019)
		return .40*math.Sin(q)+.22*math.Sin(q*2)+.18*brightness*math.Sin(3*phase)+.12*math.Sin(4*phase)+.08*math.Sin(phase*.5)
	case "gmtactic1":
		// Hollow struck-metal resonance and low octave give the sparse bed
		// its own color, without extra percussion that competes with cues.
		q:=phase+.72*math.Sin(phase*1.41421356237)*(.68+.32*brightness)
		return .34*math.Sin(q)+.26*math.Sin(phase*.5)+.18*math.Sin(phase*2.718281828)+.13*brightness*math.Sin(phase*3.41421356237)+.09*math.Sin(phase*1.997)
	case "gmenbase":
		// Lower reed and octave drawbars, with a slow expressive swell.
		q:=phase+.18*math.Sin(phase*.007)
		return .19*math.Sin(q)+.28*math.Sin(q*.5)+.28*math.Sin(q*2)+.16*math.Sin(q*3)+.09*brightness*math.Sin(q*4)
	default:
		panic("missing score voice: "+role)
	}
}

// Deliberate instrument-register choices. The pads retain the authored
// harmony, but distribute notes differently than the old close voicing.
func scoreVoicing(role string, section, bar, voice, pitch int) int {
	switch role {
	case "gmgeo1":
		if voice==2 { return pitch+12 }
	case "gmtactic1":
		if section==1 && voice==1 { return pitch-12 }
		if voice==2 && (section==1 || bar%2==0) { return pitch+12 }
	case "gmenbase":
		if voice==0 || voice==1 && bar%2==0 { return pitch-12 }
	}
	return pitch
}

func renderScore(p scoreProfile) []byte {
	n := p.seconds*scoreRate
	mix := make([]float64, n)
	bar := n/scoreBars
	groove, ok := scoreGrooves[p.name]
	if !ok { panic("missing score groove: "+p.name) }
	// Envelopes use absolute sample positions and each oscillator starts
	// at zero; all note endpoints are zero. No global-time frequency jumps.
	note := func(start, length, pitch int, gain float64, kind int) {
		if pitch == 0 || length <= 1 { return }
		freq := 440*math.Pow(2, float64(pitch-69)/12)
		step := 2*math.Pi*freq/scoreRate
		attack, release := float64(length)*.12, float64(length)*.22
		if kind == 0 { attack,release = float64(length)*.25,float64(length)*.3 }
		if kind == 2 { attack,release = float64(length)*.04,float64(length)*.48 }
		if kind == 3 { attack,release = float64(length)*.04,float64(length)*.55 }
		if p.name=="gmenbase" && (kind==0 || kind==1) { attack,release=float64(length)*.32,float64(length)*.38 }
		if p.name=="gmtactic1" && kind==0 { attack,release=float64(length)*.19,float64(length)*.37 }
		if p.name=="gminter" && kind==1 { attack,release=float64(length)*.055,float64(length)*.32 }
		if p.name=="gmgeo1" && kind==1 { attack,release=float64(length)*.17,float64(length)*.28 }
		phase := 0.0
		for i:=0;i<length && start+i<n;i++ {
			env:=math.Min(1,math.Min(float64(i)/attack,float64(length-1-i)/release))
			v:=scoreVoice(p.name,kind,phase,float64(i)/float64(length-1))
			mix[start+i]+=gain*env*v
			phase+=step
		}
	}
	development, ok := scoreDevelopment[p.name]
	if !ok { panic("missing score development: "+p.name) }
	phrases := [3]scorePhrase{{p.roots,p.chords,p.melody},development[0],development[1]}
	baseGroove := groove
	for i:=0; i<scoreBars; i++ {
		section, idx := i/8, i%8
		phrase:=phrases[section]
		root:=phrase.roots[idx]
		start:=i*bar
		groove=baseGroove
		// Lower-density middle for survey/tactical; heightened middle in
		// interception; a restrained reprise in all roles.
		switch section {
		case 1:
			if p.name=="gminter" { groove.hat=0xfafa; groove.stabs=0xa888; groove.echo*=.8 } else {
				groove.kick &= 0x1111; groove.hat &= 0x8888; groove.drums*=.8; groove.echo*=.8
			}
		case 2:
			groove.stabs &= 0xaaaa; groove.drums*=.86; groove.echo*=.8
		}
		for voice, pitch:=range phrase.chords[idx] { note(start,bar,scoreVoicing(p.name,section,idx,voice,pitch),.036*p.pad,0) }
		// A quiet long-resonance field instrument occupies the low-mid
		// register; the development changes voicing, not drum density.
		if p.name=="gmtactic1" && section==1 { note(start,bar,root+19,.014,0) }
		for subdivision:=0;subdivision<16;subdivision++ {
			t0:=start+subdivision*bar/16
			t1:=start+(subdivision+1)*bar/16
			length:=t1-t0
			if scoreStep(groove.bass,subdivision) {
				pitch:=root
				// Passing notes only on weak syncopations, never displacing
				// the chord root on the downbeat.
				if subdivision%8==7 { pitch+=12 }
				if i%2==1 && subdivision%8==3 { pitch+=7 }
				gain:=.076
				if p.pulse { gain=.088 }
				note(t0,length*3/4,pitch,gain,2)
			}
			if scoreStep(groove.stabs,subdivision) {
				for _,pitch:=range phrase.chords[idx] { note(t0,length,pitch,.024*p.pad*groove.plucks,3) }
			}
			if scoreStep(groove.kick,subdivision) { scoreHit(mix,t0,length*3/4,0,.074*groove.drums) }
			if scoreStep(groove.snare,subdivision) { scoreHit(mix,t0,length,1,.028*groove.drums) }
			if scoreStep(groove.hat,subdivision) {
				gain:=.012
				if subdivision%4==3 { gain=.017 }
				scoreHit(mix,t0,length/2,2,gain*groove.drums)
			}
		}
		for beat:=0;beat<4;beat++ {
			t0:=start+beat*bar/4
			t1:=start+(beat+1)*bar/4
			beatLen:=t1-t0
			pitch:=phrase.melody[idx][beat]
			if p.name=="gmenbase" && pitch!=0 && beat!=3 { pitch-=12 }
			note(t0,beatLen*3/4,pitch,.085*p.lead,1)
			// A quiet, gated echo gives the motif space without leaking
			// across the phrase or obscuring the next primary note.
			note(t0+beatLen*3/4,beatLen/4,pitch,.022*p.lead*groove.echo,3)
		}
	}

	b:=make([]byte,44+2*n)
	copy(b,"RIFF")
	binary.LittleEndian.PutUint32(b[4:],uint32(len(b)-8))
	copy(b[8:],"WAVEfmt ")
	binary.LittleEndian.PutUint32(b[16:],16)
	binary.LittleEndian.PutUint16(b[20:],1)
	binary.LittleEndian.PutUint16(b[22:],1)
	binary.LittleEndian.PutUint32(b[24:],scoreRate)
	binary.LittleEndian.PutUint32(b[28:],scoreRate*2)
	binary.LittleEndian.PutUint16(b[32:],2)
	binary.LittleEndian.PutUint16(b[34:],16)
	copy(b[36:],"data")
	binary.LittleEndian.PutUint32(b[40:],uint32(n*2))
	// Equal-format score with a deliberate headroom margin; do not normalize
	// each track independently, as that would erase their relative dynamics.
	for i,v:=range mix {
		fade:=math.Min(1,math.Min(float64(i),float64(n-1-i))/float64(scoreRate/8))
		v=math.Round(v*fade*32767)
		if math.Abs(v)>32767 { panic("score mix exceeded PCM headroom") }
		binary.LittleEndian.PutUint16(b[44+2*i:],uint16(int16(v)))
	}
	return b
}

var scoreCache struct {
	sync.Once
	tracks map[string][]byte
}

func originalScoreTracks() map[string][]byte {
	scoreCache.Do(func(){
		scoreCache.tracks=make(map[string][]byte,len(scoreProfiles))
		for _,p:=range scoreProfiles { scoreCache.tracks["SOUND/"+p.name+".wav"]=renderScore(p) }
	})
	// Each outputs() call owns its returned bytes.
	out:=make(map[string][]byte,len(scoreCache.tracks))
	for name,b:=range scoreCache.tracks { out[name]=append([]byte(nil),b...) }
	return out
}
