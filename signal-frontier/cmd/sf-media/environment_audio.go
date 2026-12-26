package main

import (
    "encoding/binary"
    "math"
)

// Original relay-habitat ventilation and electrical room tone. The six-second
// periodic waveform uses integer Fourier bins, so the loop joins continuously.
// No music, recordings, third-party samples or effects IDs 0–39 are changed.
func relayRoomTone() []byte {
    const rate = 22050
    const seconds = 6
    const count = rate*seconds
    samples := make([]float64,count)
    // Deterministic phase and a shaped spectrum; low pressure noise and
    // softer broad duct hiss, with occasional smooth pressure fluctuations.
    state := uint32(61741)
    for k := 1; k <= 192; k++ {
        state = state*1664525 + 1013904223
        phase := 2*math.Pi*float64(state)/4294967296.0
        state = state*1664525 + 1013904223
        f := 31 + int(state%980)
        bin := f*seconds + k%seconds
        band := 0.32*math.Exp(-math.Pow((float64(f)-520)/360,2)) + 0.9*math.Exp(-math.Pow((float64(f)-105)/71,2))
        gain := band*200/math.Sqrt(1+float64(k)/20)
        for i := range samples {
            samples[i] += gain*math.Sin(2*math.Pi*float64(bin*i)/count+phase)
        }
    }
    b := make([]byte,44+2*count)
    copy(b,"RIFF")
    binary.LittleEndian.PutUint32(b[4:],uint32(len(b)-8))
    copy(b[8:],"WAVEfmt ")
    binary.LittleEndian.PutUint32(b[16:],16)
    binary.LittleEndian.PutUint16(b[20:],1)
    binary.LittleEndian.PutUint16(b[22:],1)
    binary.LittleEndian.PutUint32(b[24:],rate)
    binary.LittleEndian.PutUint32(b[28:],rate*2)
    binary.LittleEndian.PutUint16(b[32:],2)
    binary.LittleEndian.PutUint16(b[34:],16)
    copy(b[36:],"data")
    binary.LittleEndian.PutUint32(b[40:],count*2)
    for i, noise := range samples {
        t := float64(i)/rate
        modulation := .78 + .13*math.Cos(2*math.Pi*t/3) + .09*math.Sin(2*math.Pi*t/2)
        fan := 820*math.Sin(2*math.Pi*float64(337*i)/count) + 360*math.Sin(2*math.Pi*float64(674*i)/count+.7)
        x := int16(math.Round(modulation*(noise+fan)))
        binary.LittleEndian.PutUint16(b[44+2*i:],uint16(x))
    }
    return b
}

// The existing catalog remains intact at the payload level; increase only the
// index size/absolute offsets and append the new WAV. Fail closed if another
// workcell changes the ID range, rather than silently colliding.
func appendRelayAmbience(cat []byte) []byte {
    if len(cat)<320 || binary.LittleEndian.Uint32(cat[:4])!=320 { panic("expected 40 original battle sounds") }
    wav:=relayRoomTone()
    out:=make([]byte,328,328+len(cat)-320+1+len(wav))
    copy(out,cat[:320])
    for i:=0;i<40;i++ {
        n:=binary.LittleEndian.Uint32(out[i*8:])
        binary.LittleEndian.PutUint32(out[i*8:],n+8)
    }
    binary.LittleEndian.PutUint32(out[320:],uint32(len(cat)+8))
    binary.LittleEndian.PutUint32(out[324:],uint32(len(wav)))
    out=append(out,cat[320:]...)
    out=append(out,0)
    out=append(out,wav...)
    return out
}
