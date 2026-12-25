package features

import (
	"regexp"
	"strings"
	"unicode/utf8"
)

// The pure rules behind the progress and notebook routes (see spec.md,
// "Progress" and "Lab notebook"). Nothing here touches the database or HTTP.

// MaxQuizQuestions is the most questions one lesson's quiz may have.
const MaxQuizQuestions = 50

// MaxNoteRunes is the longest notebook entry, in characters.
const MaxNoteRunes = 20000

var slugPattern = regexp.MustCompile(`^[a-z0-9]+(-[a-z0-9]+)*$`)

// Slug is a lesson or experiment id such as "antennas" or "ws1040-noaa".
type Slug string

// Problem is an expected, user-facing reason a request was refused.
// Kind is machine-readable; Message is shown to the person.
type Problem struct {
	Kind    string
	Message string
}

// ParseSlug checks that text is a valid lesson or experiment id.
//
// text is the id from the URL. It returns the Slug, or a Problem of kind
// "bad_id" when it is empty, longer than 40 characters, or not lowercase
// words joined by single hyphens.
func ParseSlug(text string) (Slug, *Problem) {
	if len(text) == 0 || len(text) > 40 || !slugPattern.MatchString(text) {
		return "", &Problem{"bad_id", "Unknown lesson or experiment"}
	}
	return Slug(text), nil
}

// Progress is what is saved for one lesson.
type Progress struct {
	Completed bool
	BestScore int
	Total     int
}

// CheckAttempt validates one finished quiz attempt or "mark complete" click.
//
// score is the number of right answers and total the number of questions;
// both are 0 when the person only marks the lesson read. It returns a
// Problem of kind "bad_score" when they are negative, score exceeds total,
// or total exceeds MaxQuizQuestions.
func CheckAttempt(score, total int) *Problem {
	if score < 0 || total < 0 || score > total || total > MaxQuizQuestions {
		return &Problem{"bad_score", "The score must be between 0 and the number of questions"}
	}
	return nil
}

// MergeProgress returns the progress to store after a new attempt.
//
// old is what was stored (the zero value when nothing was), next the new
// attempt. A lesson once completed stays completed. The best score is kept
// as a fraction: the new attempt replaces it only when it is a better share
// of its questions, or when the quiz changed size and the old score no
// longer fits it. An attempt with no questions keeps the old score.
func MergeProgress(old, next Progress) Progress {
	merged := Progress{Completed: old.Completed || next.Completed, BestScore: old.BestScore, Total: old.Total}
	if next.Total == 0 {
		return merged
	}
	better := old.Total == 0 || next.BestScore*old.Total > old.BestScore*next.Total
	if better || old.BestScore > next.Total {
		merged.BestScore, merged.Total = next.BestScore, next.Total
	}
	return merged
}

// CleanNote trims a notebook entry and checks its length.
//
// body is the text the person typed. It returns the trimmed text (empty
// means "delete the entry"), or a Problem of kind "too_long" past
// MaxNoteRunes characters.
func CleanNote(body string) (string, *Problem) {
	clean := strings.TrimSpace(body)
	if utf8.RuneCountInString(clean) > MaxNoteRunes {
		return "", &Problem{"too_long", "Notes can be at most 20,000 characters"}
	}
	return clean, nil
}
