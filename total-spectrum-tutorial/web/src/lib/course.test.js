import { test } from 'node:test';
import assert from 'node:assert/strict';
import { units, lessons, courseOrder, neighbours, unitOf } from './course.js';
import { experiments, experimentsById, DEVICES } from './experiments.js';
import { byLesson, doneCount, nextLesson, score, passed } from './progress.js';
import { glossary } from './glossary.js';

const slug = /^[a-z0-9]+(-[a-z0-9]+)*$/; // the server's rule (features/rules.go)

test('every unit lesson exists, once', () => {
	const ids = units.flatMap((u) => u.lessons);
	assert.equal(new Set(ids).size, ids.length);
	assert.deepEqual([...ids].sort(), Object.keys(lessons).sort());
});

test('lessons are well formed', () => {
	for (const l of courseOrder()) {
		assert.match(l.id, slug);
		assert.ok(l.id.length <= 40);
		assert.ok(l.quiz.length >= 3 && l.quiz.length <= 50, l.id);
		assert.ok(l.sources.length >= 1, `${l.id} cites a source`);
		for (const s of l.sources) assert.match(s.url, /^https:\/\//);
		for (const q of l.quiz) {
			assert.ok(q.answer >= 0 && q.answer < q.choices.length, `${l.id}: ${q.q}`);
			assert.equal(new Set(q.choices).size, q.choices.length, `${l.id}: duplicate choice`);
			assert.ok(q.why.length > 5);
		}
		assert.equal(experimentsById(l.experiments).length, l.experiments.length, `${l.id} names an unknown experiment`);
	}
});

test('beginner lessons come first and expert modules last', () => {
	const rank = { Beginner: 0, Intermediate: 1, Expert: 2 };
	const levels = courseOrder().map((l) => rank[l.level]);
	assert.deepEqual(levels, [...levels].sort());
	assert.equal(courseOrder().at(-1)?.level, 'Expert');
});

test('experiments are well formed and all used', () => {
	const used = new Set(courseOrder().flatMap((l) => l.experiments));
	const ids = experiments.map((e) => e.id);
	assert.equal(new Set(ids).size, ids.length);
	for (const e of experiments) {
		assert.match(e.id, slug);
		assert.ok(DEVICES.includes(e.device));
		assert.ok(e.steps.length >= 2, e.id);
		assert.ok(used.has(e.id), `${e.id} is in no lesson`);
		if (e.transmits) {
			assert.ok(e.device === 'UV-9G' || e.steps.join(' ').includes('UV-9G') || e.steps.join(' ').includes('GMRS'), e.id);
			assert.ok(e.safety?.some((s) => s.includes('call sign')), `${e.id} transmits, so it must remind about ID`);
		}
		if (e.device === 'RTL-SDR') assert.ok(e.sdr, `${e.id} opens the Spectrum Lab`);
	}
});

test('pager and unit lookups', () => {
	assert.equal(neighbours('waves').prev, null);
	assert.equal(neighbours('waves').next?.id, 'spectrum');
	assert.equal(neighbours('link-budget').next, null);
	assert.equal(unitOf('wifi')?.id, 'wireless');
	assert.equal(unitOf('nope'), null);
});

test('progress helpers', () => {
	const saved = byLesson([{ lesson: 'waves', completed: true, best_score: 4, total: 4 }, { lesson: 'spectrum', completed: false, best_score: 1, total: 4 }]);
	assert.equal(doneCount(['waves', 'spectrum'], saved), 1);
	assert.equal(nextLesson(['waves', 'spectrum', 'decibels'], saved), 'spectrum');
	assert.equal(nextLesson(['waves'], saved), null);
	assert.equal(score([1, 2, 0], [1, 0, 0]), 2);
	assert.ok(passed(3, 4) && !passed(2, 4) && !passed(0, 0));
});

test('glossary is sorted and unique', () => {
	const terms = glossary.map((g) => g.term.toLowerCase());
	assert.deepEqual(terms, [...terms].sort((a, b) => a.localeCompare(b)));
	assert.equal(new Set(terms).size, terms.length);
});
