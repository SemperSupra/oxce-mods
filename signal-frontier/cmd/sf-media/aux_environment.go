package main

import (
	"encoding/binary"
	"math"
)

// auxEquipmentTone is an original fixture-only air-handling texture.
// All components use integer bins over six seconds, including the pressure
// envelope: no recordings, samples, melodies or third-party components.
func auxEquipmentTone() []byte {
	const rate = 22050
	const count = 6 * rate
	b := make([]byte, 44+2*count)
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
	binary.LittleEndian.PutUint32(b[40:], count*2)
	type partial struct{ bin, gain, phase float64 }
	partials := []partial{{198, 180, .21}, {438, 490, .89}, {876, 290, 1.91}, {1314, 130, .67}, {1672, 170, 2.98}}
	state := uint32(821347)
	for i := 0; i < 104; i++ {
		state = state*1664525 + 1013904223
		f := float64(104 + state%1950)
		state = state*1664525 + 1013904223
		phase := 2 * math.Pi * float64(state) / 4294967296.0
		gain := 105*math.Exp(-math.Pow((f-940)/680, 2)) + 18*math.Exp(-math.Pow((f-210)/140, 2))
		partials = append(partials, partial{f*6 + float64(i%6), gain, phase})
	}
	for i := 0; i < count; i++ {
		s := 2 * math.Pi * float64(i) / count
		v := 0.0
		for _, p := range partials {
			v += p.gain * math.Sin(p.bin*s+p.phase)
		}
		// Two unhurried pressure waves and a quieter asymmetrical vibration.
		env := .74 + .14*math.Sin(2*s+.6) + .09*math.Sin(3*s+1.1)
		v = env*v + 120*math.Sin(347*s+.5)*(.5+.5*math.Sin(s+1.7))
		binary.LittleEndian.PutUint16(b[44+2*i:], uint16(int16(math.Round(v))))
	}
	return b
}

// The append-only catalog slot is reserved at 42. Every prior payload is
// copied intact; only their index offsets shift by eight bytes.
func appendAuxEquipmentTone(cat []byte) []byte {
	const existing = 42
	const oldIndex = existing * 8
	const newIndex = (existing + 1) * 8
	if len(cat) <= oldIndex || binary.LittleEndian.Uint32(cat[:4]) != oldIndex {
		panic("expected 42 prior battle sounds")
	}
	end := oldIndex
	for i := 0; i < existing; i++ {
		pos := int(binary.LittleEndian.Uint32(cat[i*8:]))
		size := int(binary.LittleEndian.Uint32(cat[i*8+4:]))
		if pos != end || size < 44 || pos+1+size > len(cat) || cat[pos] != 0 || string(cat[pos+1:pos+5]) != "RIFF" {
			panic("invalid existing original battle catalog")
		}
		end = pos + 1 + size
	}
	if end != len(cat) {
		panic("trailing battle catalog data")
	}
	wav := auxEquipmentTone()
	out := make([]byte, newIndex, newIndex+len(cat)-oldIndex+1+len(wav))
	copy(out, cat[:oldIndex])
	for i := 0; i < existing; i++ {
		n := binary.LittleEndian.Uint32(out[i*8:])
		binary.LittleEndian.PutUint32(out[i*8:], n+8)
	}
	binary.LittleEndian.PutUint32(out[oldIndex:], uint32(len(cat)+8))
	binary.LittleEndian.PutUint32(out[oldIndex+4:], uint32(len(wav)))
	out = append(out, cat[oldIndex:]...)
	out = append(out, 0)
	return append(out, wav...)
}
