package features_test

import (
	"strings"
	"testing"

	"app/features"
	"app/internal/coretest"
	"app/migrations"
)

func lessons(c *coretest.Client) []any {
	return c.Do("GET", "/api/progress", nil, 200)["lessons"].([]any)
}
func notes(c *coretest.Client) []any { return c.Do("GET", "/api/notes", nil, 200)["notes"].([]any) }

func TestAccess(t *testing.T) {
	s := coretest.New(t, migrations.FS, features.Routes())
	s.CheckAccess()
}

func TestProgress(t *testing.T) {
	s := coretest.New(t, migrations.FS, features.Routes())
	ann, bob := s.SignUp("ann", false), s.SignUp("bob", false)

	ann.Do("PUT", "/api/progress/Bad_Id", map[string]any{"score": 1, "total": 2}, 404)
	ann.Do("PUT", "/api/progress/waves", map[string]any{"score": 3, "total": 2}, 400)
	ann.Do("PUT", "/api/progress/waves", map[string]any{"score": 1, "total": 2, "extra": 1}, 400)

	ann.Do("PUT", "/api/progress/waves", map[string]any{"score": 2, "total": 4}, 200)
	got := ann.Do("PUT", "/api/progress/waves", map[string]any{"score": 1, "total": 4, "completed": true}, 200)
	if got["best_score"].(float64) != 2 || got["completed"] != true {
		t.Fatalf("best score or completion lost: %v", got)
	}
	if len(lessons(ann)) != 1 || len(lessons(bob)) != 0 {
		t.Fatal("users must see only their own progress")
	}
	ann.Do("DELETE", "/api/progress", nil, 200)
	if len(lessons(ann)) != 0 {
		t.Fatal("reset left progress behind")
	}
}

func TestNotes(t *testing.T) {
	s := coretest.New(t, migrations.FS, features.Routes())
	ann, bob := s.SignUp("ann", false), s.SignUp("bob", false)

	ann.Do("PUT", "/api/notes/ws1040-noaa", map[string]any{"text": strings.Repeat("a", 20001)}, 400)
	ann.Do("PUT", "/api/notes/not%20ok", map[string]any{"text": "x"}, 404)
	ann.Do("PUT", "/api/notes/ws1040-noaa", map[string]any{"text": " WX3 loud and clear "}, 200)
	ann.Do("PUT", "/api/notes/ws1040-noaa", map[string]any{"text": "WX3, then WX5"}, 200)
	n := notes(ann)
	if len(n) != 1 || n[0].(map[string]any)["text"] != "WX3, then WX5" {
		t.Fatalf("note not updated: %v", n)
	}
	if len(notes(bob)) != 0 {
		t.Fatal("users must see only their own notes")
	}
	ann.Do("PUT", "/api/notes/ws1040-noaa", map[string]any{"text": "  "}, 200)
	if len(notes(ann)) != 0 {
		t.Fatal("blank text should delete the note")
	}
}
