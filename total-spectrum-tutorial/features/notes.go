package features

import (
	"net/http"

	"app/internal/core"
)

type noteItem struct {
	Experiment string `json:"experiment"`
	Text       string `json:"text"`
	UpdatedAt  int64  `json:"updated_at"`
}

type noteInput struct {
	Text string `json:"text"`
}

func notesRoutes() []core.Route {
	return []core.Route{
		{Method: "GET", Path: "/api/notes", Access: core.User, Handler: notesList},
		{Method: "PUT", Path: "/api/notes/{id}", Access: core.User, Handler: notesSave},
	}
}

func notesList(a *core.App, w http.ResponseWriter, r *http.Request) error {
	rows, err := a.DB.QueryContext(r.Context(),
		"SELECT experiment, body, updated_at FROM notes WHERE user_id = ? ORDER BY updated_at DESC, experiment",
		core.CurrentUser(r).ID)
	if err != nil {
		return err
	}
	defer rows.Close()
	items := []noteItem{}
	for rows.Next() {
		var it noteItem
		if err := rows.Scan(&it.Experiment, &it.Text, &it.UpdatedAt); err != nil {
			return err
		}
		items = append(items, it)
	}
	if err := rows.Err(); err != nil {
		return err
	}
	return core.JSON(w, map[string]any{"notes": items})
}

// notesSave stores the notebook entry for one experiment. Empty text
// deletes the entry, so clearing the box and saving removes it.
func notesSave(a *core.App, w http.ResponseWriter, r *http.Request) error {
	experiment, p := ParseSlug(r.PathValue("id"))
	if p != nil {
		return fail(p)
	}
	var in noteInput
	if err := core.Decode(w, r, &in); err != nil {
		return err
	}
	text, p := CleanNote(in.Text)
	if p != nil {
		return fail(p)
	}
	uid := core.CurrentUser(r).ID
	var err error
	if text == "" {
		_, err = a.DB.ExecContext(r.Context(), "DELETE FROM notes WHERE user_id = ? AND experiment = ?", uid, string(experiment))
	} else {
		_, err = a.DB.ExecContext(r.Context(),
			`INSERT INTO notes (user_id, experiment, body, updated_at) VALUES (?, ?, ?, unixepoch())
			 ON CONFLICT (user_id, experiment) DO UPDATE SET body = excluded.body, updated_at = excluded.updated_at`,
			uid, string(experiment), text)
	}
	if err != nil {
		return err
	}
	return core.JSON(w, noteItem{Experiment: string(experiment), Text: text})
}
