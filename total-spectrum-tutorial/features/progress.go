package features

import (
	"database/sql"
	"errors"
	"net/http"

	"app/internal/core"
)

type progressItem struct {
	Lesson    string `json:"lesson"`
	Completed bool   `json:"completed"`
	BestScore int    `json:"best_score"`
	Total     int    `json:"total"`
	UpdatedAt int64  `json:"updated_at"`
}

type progressInput struct {
	Score     int  `json:"score"`
	Total     int  `json:"total"`
	Completed bool `json:"completed"`
}

func progressRoutes() []core.Route {
	return []core.Route{
		{Method: "GET", Path: "/api/progress", Access: core.User, Handler: progressList},
		{Method: "PUT", Path: "/api/progress/{id}", Access: core.User, Handler: progressSave},
		{Method: "DELETE", Path: "/api/progress", Access: core.User, Handler: progressReset},
	}
}

// fail turns a Problem from the pure rules into the error the user sees.
func fail(p *Problem) error {
	if p.Kind == "bad_id" {
		return core.Fail(http.StatusNotFound, "%s", p.Message)
	}
	return core.Fail(http.StatusBadRequest, "%s", p.Message)
}

func progressList(a *core.App, w http.ResponseWriter, r *http.Request) error {
	rows, err := a.DB.QueryContext(r.Context(),
		`SELECT lesson, completed, best_score, total, updated_at FROM progress
		 WHERE user_id = ? ORDER BY lesson`, core.CurrentUser(r).ID)
	if err != nil {
		return err
	}
	defer rows.Close()
	items := []progressItem{}
	for rows.Next() {
		var it progressItem
		if err := rows.Scan(&it.Lesson, &it.Completed, &it.BestScore, &it.Total, &it.UpdatedAt); err != nil {
			return err
		}
		items = append(items, it)
	}
	if err := rows.Err(); err != nil {
		return err
	}
	return core.JSON(w, map[string]any{"lessons": items})
}

// progressSave records a quiz attempt or a "mark complete" click, keeping
// the best score (see MergeProgress). Read and write share a transaction so
// two tabs cannot lose each other's result.
func progressSave(a *core.App, w http.ResponseWriter, r *http.Request) error {
	lesson, p := ParseSlug(r.PathValue("id"))
	if p != nil {
		return fail(p)
	}
	var in progressInput
	if err := core.Decode(w, r, &in); err != nil {
		return err
	}
	if p := CheckAttempt(in.Score, in.Total); p != nil {
		return fail(p)
	}
	uid := core.CurrentUser(r).ID
	tx, err := a.DB.BeginTx(r.Context(), nil)
	if err != nil {
		return err
	}
	defer tx.Rollback()
	var old Progress
	err = tx.QueryRowContext(r.Context(),
		"SELECT completed, best_score, total FROM progress WHERE user_id = ? AND lesson = ?", uid, string(lesson)).
		Scan(&old.Completed, &old.BestScore, &old.Total)
	if err != nil && !errors.Is(err, sql.ErrNoRows) {
		return err
	}
	merged := MergeProgress(old, Progress{Completed: in.Completed, BestScore: in.Score, Total: in.Total})
	_, err = tx.ExecContext(r.Context(),
		`INSERT INTO progress (user_id, lesson, completed, best_score, total, updated_at)
		 VALUES (?, ?, ?, ?, ?, unixepoch())
		 ON CONFLICT (user_id, lesson) DO UPDATE SET completed = excluded.completed,
		   best_score = excluded.best_score, total = excluded.total, updated_at = excluded.updated_at`,
		uid, string(lesson), merged.Completed, merged.BestScore, merged.Total)
	if err != nil {
		return err
	}
	if err := tx.Commit(); err != nil {
		return err
	}
	return core.JSON(w, progressItem{Lesson: string(lesson), Completed: merged.Completed,
		BestScore: merged.BestScore, Total: merged.Total})
}

// progressReset forgets every lesson's progress for the signed-in user.
// Notebook entries are kept.
func progressReset(a *core.App, w http.ResponseWriter, r *http.Request) error {
	if _, err := a.DB.ExecContext(r.Context(), "DELETE FROM progress WHERE user_id = ?", core.CurrentUser(r).ID); err != nil {
		return err
	}
	return core.JSON(w, map[string]bool{"ok": true})
}
