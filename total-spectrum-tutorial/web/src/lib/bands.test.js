import { test } from 'node:test';
import assert from 'node:assert/strict';
import { services, servicesBetween, canTune, gmrs, ituBands } from './bands.js';

test('services are well formed', () => {
	for (const s of services) {
		assert.ok(s.lo > 0 && s.hi >= s.lo, s.name);
		assert.ok(s.note.length > 10, s.name);
	}
});

test('ITU bands tile 3 kHz to 300 GHz', () => {
	for (let i = 1; i < ituBands.length; i++) assert.equal(ituBands[i].lo, ituBands[i - 1].hi);
});

test('device coverage', () => {
	assert.ok(canTune('ws1040', 162.55e6));
	assert.ok(canTune('uv9g', 462.5625e6));
	assert.ok(!canTune('uv9g', 851e6));
	assert.ok(canTune('sdr', 1090e6));
	assert.ok(!canTune('ws1040', 2.4e9));
	assert.deepEqual(servicesBetween(162e6, 163e6).map((s) => s.name), ['Marine VHF', 'NOAA Weather Radio']);
});

test('GMRS has 22 channels and 8 repeater pairs 5 MHz apart', () => {
	assert.equal(gmrs.filter((c) => !c.repeater).length, 22);
	const pairs = gmrs.filter((c) => c.repeater);
	assert.equal(pairs.length, 8);
	for (const p of pairs) assert.ok(Math.abs(p.inputMhz - p.mhz - 5) < 1e-9);
	assert.equal(gmrs[0].mhz, 462.5625);
});
