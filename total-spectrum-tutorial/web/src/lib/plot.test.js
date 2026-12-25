import { test } from 'node:test';
import assert from 'node:assert/strict';
import { linePath, logX, linX, range } from './plot.js';

test('linePath spans the box', () => {
	assert.equal(linePath([0, 1], 100, 50, 0, 1), 'M0.0,50.0L100.0,0.0');
	assert.equal(linePath([5, 5, 5], 10, 10, 0, 10), 'M0.0,5.0L5.0,5.0L10.0,5.0');
	assert.equal(linePath([1], 10, 10, 0, 1), '');
	assert.equal(linePath([99], 10, 10, 0, 1), '', 'one point draws nothing');
	assert.equal(linePath([-5, 5], 10, 10, 0, 1), 'M0.0,10.0L10.0,0.0', 'values are clamped');
});

test('axes', () => {
	assert.equal(logX(100, 1, 10000, 400), 200);
	assert.equal(linX(5, 0, 10, 100), 50);
	assert.deepEqual(range([3, 1, 2]), [1, 3]);
	assert.deepEqual(range([2, 2]), [1, 3]);
});
