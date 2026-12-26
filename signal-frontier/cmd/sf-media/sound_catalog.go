package main

import (
	"encoding/binary"
	"math"
)

// Original short PCM cues, not retail audio. The stock loader skips a one-byte
// name length before each RIFF payload. Use 22050 Hz to avoid its legacy
// sub-11025 Hz 8-bit resampling path. No music tracks or sound IDs are changed.
func cueWAV(hz, glide float64, ms int) []byte {
	const rate = 22050
	n := rate * ms / 1000
	b := make([]byte, 44+2*n)
	copy(b, "RIFF")
	binary.LittleEndian.PutUint32(b[4:], uint32(len(b)-8))
	copy(b[8:], "WAVEfmt ")
	binary.LittleEndian.PutUint32(b[16:], 16)
	binary.LittleEndian.PutUint16(b[20:], 1)
	binary.LittleEndian.PutUint16(b[22:], 1)
	binary.LittleEndian.PutUint32(b[24:], rate)
	binary.LittleEndian.PutUint32(b[28:], rate*2)
	binary.LittleEndian.PutUint16(b[32:], 2)
	binary.LittleEndian.PutUint16(b[34:], 16)
	copy(b[36:], "data")
	binary.LittleEndian.PutUint32(b[40:], uint32(2*n))
	for i := 0; i < n; i++ {
		t := float64(i) / rate
		u := float64(i) / float64(n-1)
		env := math.Min(1, t*250) * math.Pow(1-u, 2)
		phase := 2 * math.Pi * t * (hz + glide*u/2)
		v := int16(math.Round(4600 * env * (0.78*math.Sin(phase) + 0.22*math.Sin(phase*2))))
		binary.LittleEndian.PutUint16(b[44+2*i:], uint16(v))
	}
	return b
}

// Offset/size index followed by zero-length names and canonical WAV payloads.
func encodeSoundCAT(cues [][]byte) []byte {
	b := make([]byte, len(cues)*8)
	for i, wav := range cues {
		binary.LittleEndian.PutUint32(b[i*8:], uint32(len(b)))
		binary.LittleEndian.PutUint32(b[i*8+4:], uint32(len(wav)))
		b = append(b, 0)
		b = append(b, wav...)
	}
	return b
}

// Original survey-tool pulse: a short synthetic snap and falling resonant tail,
// intentionally unlike a recording of any real weapon or commercial effect.
func surveyPulseWAV() []byte {
	const rate = 22050
	b := cueWAV(330, -100, 240) // canonical PCM header, overwritten below
	n := (len(b) - 44) / 2
	state := uint32(0x20ac39d7)
	prev, phase := 0.0, 0.0
	for i := 0; i < n; i++ {
		t := float64(i) / rate
		state ^= state << 13
		state ^= state >> 17
		state ^= state << 5
		white := float64(state)/4294967295.0*2 - 1
		prev += 0.27 * (white - prev)
		phase += 2 * math.Pi * (960*math.Exp(-t*16) + 155) / rate
		attack := math.Min(1, t*900)
		tail := math.Min(1, float64(n-1-i)/rate*100)
		snap := (white - prev) * math.Exp(-t*72)
		ring := (0.65*math.Sin(phase) + 0.35*math.Sin(phase*1.63)) * math.Exp(-t*26)
		body := math.Sin(2*math.Pi*114*t) * math.Exp(-t*36)
		v := int16(math.Round(5900 * attack * tail * (0.44*snap + 0.38*ring + 0.18*body)))
		binary.LittleEndian.PutUint16(b[44+2*i:], uint16(v))
	}
	return b
}

// Original communications-style window notification family. Three related but
// distinct short resonances correspond to stock's random popup variants. This
// is a deterministic synthesis, not a sample or reconstruction of retail audio.
func uiPopupWAV(variant int) []byte {
	const rate = 22050
	hz := [...]float64{486, 571, 653}[variant]
	ms := [...]int{148, 157, 167}[variant]
	b := cueWAV(hz, 0, ms)
	n := (len(b) - 44) / 2
	for i := 0; i < n; i++ {
		t := float64(i) / rate
		u := float64(i) / float64(n-1)
		env := math.Min(1, t*220) * math.Min(1, (1-u)*7)
		phase := 2 * math.Pi * (hz*t + 1.8*(1-math.Exp(-t*26)))
		body := 0.63 * math.Sin(phase) * math.Exp(-t*14)
		ring := 0.29 * math.Sin(phase*1.72) * math.Exp(-t*30)
		glass := 0.08 * math.Sin(phase*2.83) * math.Exp(-t*47)
		v := int16(math.Round(5250 * env * (body + ring + glass)))
		binary.LittleEndian.PutUint16(b[44+2*i:], uint16(v))
	}
	return b
}

// Keep the stock default ID ranges addressable. GEO 0 is the button press;
// 1..3 are window popups. Remaining cues are first-pass synthetic game audio,
// not evidence of full event mapping, native playback or final art quality.
func soundCatalogs() map[string][]byte {
	geo := make([][]byte, 14)
	for i := range geo {
		geo[i] = cueWAV(float64(420+23*i), float64(90-11*i), 90+i*7)
	}
	geo[0] = cueWAV(880, -240, 42)
	for variant := 0; variant < 3; variant++ {
		geo[variant+1] = uiPopupWAV(variant)
	}
	battle := make([][]byte, 40)
	for i := range battle {
		battle[i] = cueWAV(float64(170+17*i), float64(-30-i), 80+i*3)
	}
	// Stock door, mechanical and inventory cue IDs; footsteps are short paired
	// variations. No claim that these are the final material-specific sounds.
	battle[2] = cueWAV(130, -90, 190)
	battle[3] = cueWAV(280, -120, 160)
	battle[5] = cueWAV(95, -45, 280)
	battle[15] = cueWAV(180, 35, 230)
	battle[17] = cueWAV(410, -150, 90)
	battle[20] = cueWAV(240, 150, 180)
	battle[21] = cueWAV(390, -160, 180)
	for i := 22; i < 38; i++ {
		battle[i] = cueWAV(float64(95+7*(i-22)), float64(-45+(i%2)*18), 55+(i-22)*3)
	}
	battle[38] = cueWAV(170, -80, 80)
	battle[39] = cueWAV(310, -120, 105)
	// Explicitly reserved ID 40; IDs 0..39 retain their original bytes.
	battle = append(battle, surveyPulseWAV())
	return map[string][]byte{"SOUND/SAMPLE.CAT": encodeSoundCAT(geo), "SOUND/SAMPLE2.CAT": encodeSoundCAT(battle)}
}

