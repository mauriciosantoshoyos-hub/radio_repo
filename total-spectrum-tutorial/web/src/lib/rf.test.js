import { test } from 'node:test';
import assert from 'node:assert/strict';
import * as rf from './rf.js';

const near = (a, b, tol = 1e-6) => assert.ok(Math.abs(a - b) <= tol, `${a} is not within ${tol} of ${b}`);

test('wavelength and frequency are inverses', () => {
	near(rf.wavelength(162.55e6), 1.8443, 1e-3);
	near(rf.wavelength(462.5625e6), 0.6481, 1e-3);
	near(rf.frequency(rf.wavelength(2.4e9)), 2.4e9, 1e-3);
});

test('antenna lengths for GMRS', () => {
	const a = rf.antennaLengths(462.5625e6);
	near(a.quarter, 0.1539, 1e-3);
	near(a.half, 2 * a.quarter, 1e-9);
	near(rf.antennaLengths(100e6, 1).half, 1.4990, 1e-3);
});

test('decibels and dBm', () => {
	near(rf.wattsToDbm(5), 36.99, 0.01);
	near(rf.wattsToDbm(0.001), 0);
	near(rf.dbmToWatts(30), 1);
	near(rf.toDb(2), 3.0103, 1e-4);
	near(rf.fromDb(rf.toDb(7.3)), 7.3);
});

test('free-space path loss matches the textbook figure', () => {
	near(rf.fsplDb(1, 1000), 92.44, 1e-9);
	near(rf.fsplDb(2, 1000) - rf.fsplDb(1, 1000), 6.02, 0.01); // double the distance, 6 dB
	near(rf.freeSpaceRangeKm(rf.fsplDb(3.7, 462.5), 462.5), 3.7, 1e-9);
});

test('radio horizon', () => {
	near(rf.horizonKm(1.5), 5.046, 0.01);
	near(rf.lineOfSightKm(1.5, 1.5), 2 * rf.horizonKm(1.5));
	assert.equal(rf.horizonKm(-3), 0);
});

test('noise and sensitivity', () => {
	near(rf.thermalNoiseDbm(1), -174);
	near(rf.thermalNoiseDbm(12500), -133.03, 0.01);
	near(rf.sensitivityDbm(12500, 6, 12), -115.03, 0.01);
});

test('link budget adds up', () => {
	const b = rf.linkBudget({ txWatts: 5, txGainDbi: 0, rxGainDbi: 0, lossesDb: 10, km: 2, mhz: 462.5625, sensitivityDbm: -120 });
	near(b.receivedDbm, b.eirpDbm - b.pathLossDb - 10);
	near(b.marginDb, b.receivedDbm + 120);
});

test('Carson, Shannon, superhet and Doppler', () => {
	assert.equal(rf.carsonHz(5000, 3000), 16000);
	near(rf.shannonBps(1e6, 0), 1e6);
	near(rf.shannonBps(20e6, 30), 20e6 * Math.log2(1001));
	assert.deepEqual(rf.superhet(100e6, 10.7e6, true), { loHz: 110.7e6, imageHz: 121.4e6 });
	assert.deepEqual(rf.superhet(100e6, 10.7e6, false), { loHz: 89.3e6, imageHz: 78.6e6 });
	near(rf.dopplerHz(145.8e6, 7660), 3725, 1);
});

test('SWR', () => {
	assert.equal(rf.swrInfo(1).reflected, 0);
	near(rf.swrInfo(2).reflected, 1 / 9);
	near(rf.swrInfo(3).reflected, 0.25);
	assert.equal(rf.swrFor(25), 2);
	assert.equal(rf.swrFor(100), 2);
});

test('AM and FM signals', () => {
	near(rf.amSignal(0, 10, 1, 0.5), 1.5);
	near(rf.fmSignal(0, 10, 1, 3), 1);
	assert.equal(rf.sample((t) => t, 5, 1).length, 5);
	assert.deepEqual(rf.sample((t) => t, 3, 2), [0, 1, 2]);
});

test('QAM constellations have unit power and decode cleanly without noise', () => {
	for (const m of [4, 16, 64, 256, 1024, 4096]) {
		const pts = rf.qamPoints(m);
		assert.equal(pts.length, m);
		near(pts.reduce((s, p) => s + p.i ** 2 + p.q ** 2, 0) / m, 1, 1e-9);
		assert.equal(new Set(pts.map((p) => p.bits)).size, m);
	}
	const clean = rf.simulateQam(16, 60, 200, rf.seededRandom(1));
	assert.equal(clean.errors, 0);
	const noisy = rf.simulateQam(256, 10, 400, rf.seededRandom(1));
	assert.ok(noisy.errors > 50, 'low SNR must cause errors');
});

test('seeded random is repeatable and in range', () => {
	const a = rf.seededRandom(42);
	const b = rf.seededRandom(42);
	for (let i = 0; i < 100; i++) {
		const v = a();
		assert.equal(v, b());
		assert.ok(v >= 0 && v < 1);
	}
});

test('magnitudes find a sine', () => {
	const x = rf.sample((t) => 0.8 * Math.sin(2 * Math.PI * 5 * t), 64, 63 / 64);
	const m = rf.magnitudes(x);
	near(m[5], 0.8, 1e-9);
	near(m[3], 0, 1e-9);
});

test('square wave and clipping make odd harmonics', () => {
	near(rf.squareFromHarmonics(0.25, 1), 4 / Math.PI);
	near(rf.squareFromHarmonics(0.25, 400), 1, 0.01);
	const clipped = rf.magnitudes(rf.sample((t) => rf.clippedSine(t, 3, 1), 64, 63 / 64));
	assert.ok(clipped[3] > 0.1, 'hard clipping must make a 3rd harmonic');
	near(clipped[2], 0, 1e-9);
});

test('Wi-Fi and Bluetooth channel frequencies', () => {
	assert.deepEqual([1, 6, 11, 14].map(rf.wifi24Mhz), [2412, 2437, 2462, 2484]);
	assert.equal(rf.wifiHighMhz(36, '5'), 5180);
	assert.equal(rf.wifiHighMhz(1, '6'), 5955);
	assert.deepEqual([37, 0, 10, 38, 11, 36, 39].map(rf.bleMhz), [2402, 2404, 2424, 2426, 2428, 2478, 2480]);
	const all = Array.from({ length: 40 }, (_, i) => rf.bleMhz(i));
	assert.equal(new Set(all).size, 40, 'every BLE channel has its own 2 MHz slot');
});

test('formatting', () => {
	assert.equal(rf.formatHz(162.55e6), '162.55 MHz');
	assert.equal(rf.formatHz(2.4e9), '2.4 GHz');
	assert.equal(rf.formatHz(530e3), '530 kHz');
	assert.equal(rf.formatHz(60), '60 Hz');
	assert.equal(rf.formatLength(0.6481), '64.8 cm');
	assert.equal(rf.formatLength(1.8443), '1.844 m');
});

test('waterfall colours run from dark to bright', () => {
	assert.deepEqual(rf.waterfallColor(-200, -100, 0), [8, 10, 40]);
	assert.deepEqual(rf.waterfallColor(10, -100, 0), [240, 40, 30]);
	const mid = rf.waterfallColor(-40, -100, 0);
	assert.ok(mid.every((v) => v >= 0 && v <= 255));
});
