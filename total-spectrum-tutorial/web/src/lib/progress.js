// Pure helpers that combine the course with the person's saved progress
// (see spec.md, "Progress").

/**
 * @typedef {{ lesson: string, completed: boolean, best_score: number, total: number }} Saved
 */

/**
 * Return saved progress as a map from lesson id to its row.
 * @param {Saved[]} rows what GET /api/progress returned
 * @returns {Record<string, Saved>}
 */
export const byLesson = (rows) => Object.fromEntries(rows.map((r) => [r.lesson, r]));

/**
 * Return how many of the given lessons are complete.
 * @param {string[]} ids lesson ids to count
 * @param {Record<string, Saved>} saved progress by lesson
 */
export const doneCount = (ids, saved) => ids.filter((id) => saved[id]?.completed).length;

/**
 * Return the first lesson not yet completed, in course order, or null when
 * all are done.
 * @param {string[]} order every lesson id in course order
 * @param {Record<string, Saved>} saved progress by lesson
 */
export const nextLesson = (order, saved) => order.find((id) => !saved[id]?.completed) ?? null;

/**
 * Return the score a quiz attempt earned.
 * @param {number[]} answers the right choice for each question
 * @param {(number|null)[]} picked the person's choice for each, null if unanswered
 */
export const score = (answers, picked) => answers.filter((a, i) => picked[i] === a).length;

/**
 * Return whether a quiz score passes: at least three quarters right.
 * @param {number} right questions answered correctly
 * @param {number} total questions in the quiz
 */
export const passed = (right, total) => total > 0 && right * 4 >= total * 3;
