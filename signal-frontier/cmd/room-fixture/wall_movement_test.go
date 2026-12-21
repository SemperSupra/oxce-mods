package main

import (
	"fmt"
	"testing"
)

// The stock MCD loader reads offsets 39..41 as TU_Walk, TU_Slide,
// TU_Fly. Pathfinding::INVALID_MOVE_COST is 255 (not a large walk cost).
func TestSolidWallMovementRecords(t *testing.T) {
	mcd, err := roomMCD(3)
	if err != nil {
		t.Fatal(err)
	}
	for id := 1; id < roomRecords; id++ {
		want := byte(4)
		switch id {
		case 2, 3, northPanel, westPanel:
			want = 255
		}
		for offset := 39; offset <= 41; offset++ {
			if got := mcd[id*mcdRecordSize+offset]; got != want {
				t.Errorf("record %d movement byte %d: got %d, want %d", id, offset, got, want)
			}
		}
	}
	// The access panels retain their existing door flag and traversable cost.
	// This is a source contract, not evidence that native door operation works.
	for _, id := range []int{4, accessPanel} {
		entry := mcd[id*mcdRecordSize : (id+1)*mcdRecordSize]
		if entry[35] != 1 || entry[53] != 2 {
			t.Errorf("record %d no longer has the expected north-door flags", id)
		}
	}
}

func TestSolidWallMovementValidationRejectsPassableWall(t *testing.T) {
	loft, n, err := appendOriginalLOFT(testMaster())
	if err != nil {
		t.Fatal(err)
	}
	mcd, err := roomMCD(n)
	if err != nil {
		t.Fatal(err)
	}
	mp := roomMap()
	if err := validateRoomBinary(mp, mcd, loft, n); err != nil {
		t.Fatalf("positive control: %v", err)
	}
	for _, id := range []int{2, 3, northPanel, westPanel} {
		for offset := 39; offset <= 41; offset++ {
			t.Run(fmt.Sprintf("record%d/byte%d", id, offset), func(t *testing.T) {
				bad := append([]byte(nil), mcd...)
				bad[id*mcdRecordSize+offset] = 4
				if err := validateRoomBinary(mp, bad, loft, n); err == nil {
					t.Fatal("passable intact wall passed validation")
				}
			})
		}
	}
}
