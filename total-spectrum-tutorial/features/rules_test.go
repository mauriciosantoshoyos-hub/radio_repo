package features

import (
	"strings"
	"testing"
)

func TestParseSlug(t *testing.T) {
	for _, ok := range []string{"waves", "ws1040-noaa", "iq-sdr", "a1"} {
		if _, p := ParseSlug(ok); p != nil {
			t.Errorf("%q refused: %v", ok, p)
		}
	}
	for _, bad := range []string{"", "Waves", "a--b", "-a", "a-", "a b", "a/b", strings.Repeat("a", 41)} {
		if _, p := ParseSlug(bad); p == nil || p.Kind != "bad_id" {
			t.Errorf("%q accepted", bad)
		}
	}
}

func TestCheckAttempt(t *testing.T) {
	cases := []struct {
		score, total int
		ok           bool
	}{{0, 0, true}, {3, 4, true}, {50, 50, true}, {5, 4, false}, {-1, 4, false}, {0, -1, false}, {0, 51, false}}
	for _, c := range cases {
		if got := CheckAttempt(c.score, c.total) == nil; got != c.ok {
			t.Errorf("CheckAttempt(%d, %d) ok=%v, want %v", c.score, c.total, got, c.ok)
		}
	}
}

func TestMergeProgress(t *testing.T) {
	cases := []struct {
		name      string
		old, next Progress
		want      Progress
	}{
		{"first attempt", Progress{}, Progress{BestScore: 2, Total: 4}, Progress{BestScore: 2, Total: 4}},
		{"better kept", Progress{BestScore: 2, Total: 4}, Progress{BestScore: 4, Total: 4}, Progress{BestScore: 4, Total: 4}},
		{"worse ignored", Progress{BestScore: 4, Total: 4}, Progress{BestScore: 1, Total: 4}, Progress{BestScore: 4, Total: 4}},
		{"completion sticks", Progress{Completed: true}, Progress{}, Progress{Completed: true}},
		{"mark read keeps score", Progress{BestScore: 3, Total: 4}, Progress{Completed: true}, Progress{Completed: true, BestScore: 3, Total: 4}},
		{"better share wins", Progress{BestScore: 3, Total: 4}, Progress{BestScore: 4, Total: 5}, Progress{BestScore: 4, Total: 5}},
		{"smaller quiz replaces score that no longer fits", Progress{BestScore: 5, Total: 5}, Progress{BestScore: 1, Total: 4}, Progress{BestScore: 1, Total: 4}},
	}
	for _, c := range cases {
		if got := MergeProgress(c.old, c.next); got != c.want {
			t.Errorf("%s: got %+v, want %+v", c.name, got, c.want)
		}
	}
}

// TestMergeProgressInvariants checks rules that hold for every input.
func TestMergeProgressInvariants(t *testing.T) {
	for oldScore := 0; oldScore <= 6; oldScore++ {
		for oldTotal := oldScore; oldTotal <= 6; oldTotal++ {
			for score := 0; score <= 6; score++ {
				for total := score; total <= 6; total++ {
					for _, done := range []bool{false, true} {
						old := Progress{Completed: done, BestScore: oldScore, Total: oldTotal}
						got := MergeProgress(old, Progress{BestScore: score, Total: total})
						if got.BestScore > got.Total || got.BestScore < 0 {
							t.Fatalf("%+v + %d/%d gave impossible %+v", old, score, total, got)
						}
						if done && !got.Completed {
							t.Fatalf("completion lost: %+v", got)
						}
					}
				}
			}
		}
	}
}

func TestCleanNote(t *testing.T) {
	if got, p := CleanNote("  heard WX2 at S5 \n"); p != nil || got != "heard WX2 at S5" {
		t.Errorf("got %q, %v", got, p)
	}
	if got, _ := CleanNote("   "); got != "" {
		t.Errorf("blank note should be empty, got %q", got)
	}
	if _, p := CleanNote(strings.Repeat("é", MaxNoteRunes)); p != nil {
		t.Error("a note at the limit was refused")
	}
	if _, p := CleanNote(strings.Repeat("a", MaxNoteRunes+1)); p == nil || p.Kind != "too_long" {
		t.Error("a note over the limit was accepted")
	}
}
