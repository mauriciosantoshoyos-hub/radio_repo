import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readDisplay, stepFont, resolveTheme, FONT_MAX, FONT_MIN } from './display.js';

test('reads saved choices and falls back on bad ones', () => {
	assert.deepEqual(readDisplay('dark', '20'), { theme: 'dark', font: 20 });
	assert.deepEqual(readDisplay('neon', 'x'), { theme: 'system', font: 16 });
	assert.deepEqual(readDisplay('', '99'), { theme: 'system', font: 16 });
});

test('text size moves one step and stays in range', () => {
	assert.equal(stepFont(16, 1), 17);
	assert.equal(stepFont(FONT_MAX, 1), FONT_MAX);
	assert.equal(stepFont(FONT_MIN, -1), FONT_MIN);
});

test('system theme follows the operating system', () => {
	assert.equal(resolveTheme('system', true), 'dark');
	assert.equal(resolveTheme('system', false), 'light');
	assert.equal(resolveTheme('light', true), 'light');
});
