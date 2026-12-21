package main

import (
	"bytes"
	"image"
	"image/png"
	"math"
	"testing"
)

func TestGlobeMarkerRolesAndBlink(t *testing.T) {
	data := globeMarkersPNG()
	decoded, err := png.Decode(bytes.NewReader(data))
	if err != nil {
		t.Fatal(err)
	}
	im, ok := decoded.(*image.Paletted)
	if !ok || im.Bounds() != image.Rect(0, 0, 27, 3) {
		t.Fatal("stock GlobeMarkers requires nine indexed 3x3 frames")
	}
	if !bytes.Equal(data, globeMarkersPNG()) {
		t.Fatal("nondeterministic markers")
	}
	seen := map[uint16]bool{}
	for frame := 0; frame < 9; frame++ {
		var mask uint16
		pixels := 0
		for y := 0; y < 3; y++ {
			for x := 0; x < 3; x++ {
				index := im.ColorIndexAt(frame*3+x, y)
				if index == 0 {
					_, _, _, alpha := im.Palette[index].RGBA()
					if alpha != 0 {
						t.Fatal("transparent background lost")
					}
					continue
				}
				mask |= 1 << uint(y*3+x)
				pixels++
				// Globe::drawTarget adds one for the alternate blink phase.
				// Both phases must stay opaque and in the same shade bank.
				if index == 255 || index/16 != (index+1)/16 {
					t.Fatalf("unsafe blink index %d in frame %d", index, frame)
				}
				for _, shade := range []uint8{index, index + 1} {
					r, g, b, a := im.Palette[shade].RGBA()
					if a != 65535 || r+g+b < 3*24000 {
						t.Fatalf("invisible blink shade %d in frame %d", shade, frame)
					}
				}
			}
		}
		if pixels < 4 || seen[mask] {
			t.Fatalf("frame %d must be nonempty and distinguishable without color", frame)
		}
		seen[mask] = true
	}
	// The consumer's actual three strategic states must not collapse back
	// to the same icon during output integration or refactoring.
	if !bytes.Equal(outputs()["multiplayer/sf-globe-markers.png"], data) {
		t.Fatal("generated output does not use the qualified marker sheet")
	}
}

// Diagnostic relative-luminance contrast only; the engine's actual globe
// composite and human marker recognition are separate stock/native gates.
func markerRelativeLuminance(r, g, b uint32) float64 {
	linear := func(v uint32) float64 {
		c := float64(v) / 65535
		if c <= 0.04045 {
			return c / 12.92
		}
		return math.Pow((c+0.055)/1.055, 2.4)
	}
	return 0.2126*linear(r) + 0.7152*linear(g) + 0.0722*linear(b)
}

func markerContrast(im *image.Paletted, a, b byte) float64 {
	ar, ag, ab, _ := im.Palette[a].RGBA()
	br, bg, bb, _ := im.Palette[b].RGBA()
	al, bl := markerRelativeLuminance(ar, ag, ab), markerRelativeLuminance(br, bg, bb)
	return (math.Max(al, bl) + 0.05) / (math.Min(al, bl) + 0.05)
}

func markerAnchorContrastPass(im *image.Paletted, anchor, role byte) bool {
	// Representative source palette shadow-blue, night-blue, foliage and
	// neutral swatches: not a claim that the live globe uses these exact pixels.
	for _, backdrop := range []byte{0xD6, 0xE6, 0x96, 0xC6} {
		for _, blink := range []byte{0, 1} {
			ratio := markerContrast(im, anchor+blink, backdrop)
			baseline := markerContrast(im, role+blink, backdrop)
			if ratio < 3.0 || ratio < 1.4*baseline {
				return false
			}
		}
	}
	return true
}

func TestGlobeContactAnchorKeepsRoleAndImprovesContrast(t *testing.T) {
	decoded, err := png.Decode(bytes.NewReader(globeMarkersPNG()))
	if err != nil {
		t.Fatal(err)
	}
	im, ok := decoded.(*image.Paletted)
	if !ok {
		t.Fatal("globe markers no longer indexed")
	}
	cases := []struct {
		frame, anchorY int
		shape          [3]byte
		role           byte
	}{
		{2, 0, [3]byte{2, 5, 2}, 0x50},
		{3, 1, [3]byte{7, 2, 7}, 0x50},
		{4, 1, [3]byte{5, 2, 5}, 0x50},
		{5, 1, [3]byte{2, 7, 2}, 0x30},
	}
	for _, c := range cases {
		for y, row := range c.shape {
			for x := 0; x < 3; x++ {
				want := byte(0)
				if row&(1<<uint(2-x)) != 0 {
					want = c.role
					if x == 1 && y == c.anchorY {
						want = 0x10
					}
				}
				if got := im.ColorIndexAt(c.frame*3+x, y); got != want {
					t.Fatalf("frame %d (%d,%d) changed role/silhouette: got %x want %x", c.frame, x, y, got, want)
				}
			}
		}
		anchor := im.ColorIndexAt(c.frame*3+1, c.anchorY)
		if !markerAnchorContrastPass(im, anchor, c.role) {
			t.Fatalf("frame %d lost source contrast in a representative swatch/blink phase", c.frame)
		}
		// Uniform role-color baseline (prior generator) must fail this gate,
		// including on amber mission sites where contrast was already stronger.
		if markerAnchorContrastPass(im, c.role, c.role) {
			t.Fatalf("negative control for frame %d was not rejected", c.frame)
		}
	}
}
