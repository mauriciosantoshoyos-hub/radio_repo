import { test } from 'node:test';
import assert from 'node:assert/strict';
import { binHz, peakBin, noiseFloor, tuning, sdrPresets } from './sdr.js';

test('bins map to frequencies across the sample rate', () => {
	assert.equal(binHz(0, 4, 100e6, 2e6), 99.25e6);
	assert.equal(binHz(3, 4, 100e6, 2e6), 100.75e6);
});

test('peak skips the centre spike', () => {
	assert.deepEqual(peakBin([-700, -650, -700, -100, -100, -100, -690, -720]), { index: 1, db: -65 });
	assert.deepEqual(peakBin([-700, -200, -800, -900, -600, -700]), { index: 1, db: -20 });
});

test('noise floor is the median', () => {
	assert.equal(noiseFloor([-800, -700, -100, -750, -760]), -75);
});

test('tuning builds what the server expects', () => {
	assert.deepEqual(tuning('rtl', 162.475, 2048000, false, 29.7), { source: 'rtl', center_hz: 162475000, rate_hz: 2048000, gain_tenths: 297 });
	assert.equal(tuning('demo', 1, 2048000, true, 10).gain_tenths, -1);
	for (const p of sdrPresets) assert.ok(p.center_hz >= 24e6 && p.center_hz <= 1766e6);
});
