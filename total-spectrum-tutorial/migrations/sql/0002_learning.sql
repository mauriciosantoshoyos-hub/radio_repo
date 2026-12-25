-- Course progress and lab notebook entries (see spec.md, "Progress" and
-- "Lab notebook"). Lessons and experiments live in the web app; the server
-- only stores their ids, so a lesson id is a short slug, not a foreign key.
CREATE TABLE progress (
	user_id    INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
	lesson     TEXT NOT NULL CHECK (length(lesson) BETWEEN 1 AND 40),
	completed  INTEGER NOT NULL DEFAULT 0 CHECK (completed IN (0, 1)),
	best_score INTEGER NOT NULL DEFAULT 0 CHECK (best_score >= 0),
	total      INTEGER NOT NULL DEFAULT 0 CHECK (total >= 0 AND best_score <= total),
	updated_at INTEGER NOT NULL DEFAULT (unixepoch()),
	PRIMARY KEY (user_id, lesson)
);

CREATE TABLE notes (
	user_id    INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
	experiment TEXT NOT NULL CHECK (length(experiment) BETWEEN 1 AND 40),
	body       TEXT NOT NULL,
	updated_at INTEGER NOT NULL DEFAULT (unixepoch()),
	PRIMARY KEY (user_id, experiment)
);
