// Pure radio maths used by the lessons' interactive demos (see spec.md,
// "Demos"). Every function takes its inputs as parameters and returns a new
// value; none reads the page, the clock or the network.

/** Speed of light in a vacuum, metres per second (exact, by definition). */
export const C = 299_792_458;

/**
 * Return the wavelength in metres of a wave.
 * @param {number} hz frequency in hertz (must be above 0)
 */
export const wavelength = (hz) => C / hz;

/**
 * Return the frequency in hertz of a wave with the given wavelength.
 * @param {number} metres wavelength (must be above 0)
 */
export const frequency = (metres) => C / metres;

/**
 * Return practical antenna lengths for a frequency, in metres.
 * A real wire resonates a little shorter than the free-space fraction
 * because of its thickness and end effects: shorten models that.
 * @param {number} hz design frequency
 * @param {number} [shorten] end-effect factor, about 0.95 for thin wire
 * @param {number} [velocity] velocity factor of coax, for a coax stub
 * @returns {{wave: number, half: number, quarter: number, fiveEighths: number, coaxQuarter: number}}
 */
export function antennaLengths(hz, shorten = 0.95, velocity = 0.66) {
	const wave = wavelength(hz);
	return {
		wave,
		half: (wave / 2) * shorten,
		quarter: (wave / 4) * shorten,
		fiveEighths: wave * 0.625 * shorten,
		coaxQuarter: (wave / 4) * velocity
	};
}

/** Return a power ratio in decibels. @param {number} ratio above 0 */
export const toDb = (ratio) => 10 * Math.log10(ratio);
/** Return the power ratio for a number of decibels. @param {number} db */
export const fromDb = (db) => 10 ** (db / 10);
/** Return watts as dBm (decibels relative to one milliwatt). @param {number} watts above 0 */
export const wattsToDbm = (watts) => 10 * Math.log10(watts * 1000);
/** Return dBm as watts. @param {number} dbm */
export const dbmToWatts = (dbm) => 10 ** (dbm / 10) / 1000;

/**
 * Return the free-space path loss in dB between two antennas.
 * @param {number} km distance in kilometres (above 0)
 * @param {number} mhz frequency in megahertz (above 0)
 */
export const fsplDb = (km, mhz) => 20 * Math.log10(km) + 20 * Math.log10(mhz) + 32.44;

/**
 * Return the distance to the radio horizon, in kilometres, for an antenna
 * at the given height over smooth earth, using the usual 4/3 earth radius
 * that allows for the air bending VHF and UHF waves slightly.
 * @param {number} metres antenna height above the ground
 */
export const horizonKm = (metres) => 4.12 * Math.sqrt(Math.max(0, metres));

/**
 * Return the longest line-of-sight path between two antennas, in km.
 * @param {number} h1 first antenna height, metres
 * @param {number} h2 second antenna height, metres
 */
export const lineOfSightKm = (h1, h2) => horizonKm(h1) + horizonKm(h2);

/**
 * Return the thermal noise power in dBm that any receiver of a given
 * bandwidth picks up at room temperature (290 K): -174 dBm per hertz.
 * @param {number} bandwidthHz receiver bandwidth
 */
export const thermalNoiseDbm = (bandwidthHz) => -174 + 10 * Math.log10(bandwidthHz);

/**
 * Return the weakest signal, in dBm, a receiver can use.
 * @param {number} bandwidthHz receiver bandwidth
 * @param {number} noiseFigureDb how much noise the receiver adds itself
 * @param {number} snrDb signal-to-noise ratio the mode needs
 */
export const sensitivityDbm = (bandwidthHz, noiseFigureDb, snrDb) =>
	thermalNoiseDbm(bandwidthHz) + noiseFigureDb + snrDb;

/**
 * Return a link budget: what arrives and how much spare there is.
 * @param {{txWatts: number, txGainDbi: number, rxGainDbi: number, lossesDb: number,
 *          km: number, mhz: number, sensitivityDbm: number}} link
 *   txWatts is transmitter power, the gains are each antenna's gain, lossesDb
 *   covers cables, bodies and walls, and sensitivityDbm is the receiver's limit.
 * @returns {{eirpDbm: number, pathLossDb: number, receivedDbm: number, marginDb: number}}
 */
export function linkBudget(link) {
	const eirpDbm = wattsToDbm(link.txWatts) + link.txGainDbi;
	const pathLossDb = fsplDb(link.km, link.mhz);
	const receivedDbm = eirpDbm - pathLossDb - link.lossesDb + link.rxGainDbi;
	return { eirpDbm, pathLossDb, receivedDbm, marginDb: receivedDbm - link.sensitivityDbm };
}

/**
 * Return the distance in km at which free-space loss uses up a given budget.
 * @param {number} allowedLossDb path loss the link can afford
 * @param {number} mhz frequency
 */
export const freeSpaceRangeKm = (allowedLossDb, mhz) => 10 ** ((allowedLossDb - 32.44 - 20 * Math.log10(mhz)) / 20);

/**
 * Return Carson's rule: the bandwidth an FM signal needs, in hertz.
 * @param {number} deviationHz peak frequency swing
 * @param {number} audioHz highest audio frequency sent
 */
export const carsonHz = (deviationHz, audioHz) => 2 * (deviationHz + audioHz);

/**
 * Return the Shannon limit: the most bits per second a channel can carry.
 * @param {number} bandwidthHz channel width
 * @param {number} snrDb signal-to-noise ratio
 */
export const shannonBps = (bandwidthHz, snrDb) => bandwidthHz * Math.log2(1 + fromDb(snrDb));

/**
 * Return the two frequencies a superheterodyne receiver hears for one local
 * oscillator setting: the wanted one and its image.
 * @param {number} wantedHz the frequency tuned
 * @param {number} ifHz the intermediate frequency
 * @param {boolean} highSide true when the oscillator sits above the wanted signal
 * @returns {{loHz: number, imageHz: number}}
 */
export function superhet(wantedHz, ifHz, highSide) {
	const loHz = highSide ? wantedHz + ifHz : wantedHz - ifHz;
	return { loHz, imageHz: highSide ? loHz + ifHz : loHz - ifHz };
}

/**
 * Return the Doppler shift in hertz heard from a moving transmitter.
 * @param {number} hz transmitted frequency
 * @param {number} metresPerSecond closing speed (positive when approaching)
 */
export const dopplerHz = (hz, metresPerSecond) => (hz * metresPerSecond) / C;

/**
 * Return what an SWR reading means: the share of power reflected (0..1) and
 * the return loss in dB.
 * @param {number} swr standing-wave ratio, 1 or more
 */
export function swrInfo(swr) {
	const s = Math.max(1, swr);
	const gamma = (s - 1) / (s + 1);
	const reflected = gamma * gamma;
	return { reflected, returnLossDb: reflected === 0 ? Infinity : -toDb(reflected) };
}

/**
 * Return the SWR for a load impedance on a line.
 * @param {number} loadOhms resistive load
 * @param {number} [lineOhms] line impedance, 50 for radio coax
 */
export const swrFor = (loadOhms, lineOhms = 50) =>
	loadOhms >= lineOhms ? loadOhms / lineOhms : lineOhms / loadOhms;

/**
 * Return n samples, from t = 0 to t = span, of a function of time.
 * @param {(t: number) => number} fn the signal
 * @param {number} n number of points (2 or more)
 * @param {number} span length of time covered
 * @returns {number[]}
 */
export function sample(fn, n, span) {
	return Array.from({ length: n }, (_, i) => fn((i / (n - 1)) * span));
}

/**
 * Return an AM signal at time t. depth 0..1 is the modulation depth;
 * above 1 the carrier is overmodulated and the envelope folds over.
 * @param {number} t time
 * @param {number} carrierHz carrier frequency
 * @param {number} toneHz audio tone frequency
 * @param {number} depth modulation depth
 */
export const amSignal = (t, carrierHz, toneHz, depth) =>
	(1 + depth * Math.cos(2 * Math.PI * toneHz * t)) * Math.cos(2 * Math.PI * carrierHz * t);

/**
 * Return an FM signal at time t, for a tone that swings the carrier by
 * index × toneHz either side.
 * @param {number} t time
 * @param {number} carrierHz carrier frequency
 * @param {number} toneHz audio tone frequency
 * @param {number} index modulation index (deviation / tone frequency)
 */
export const fmSignal = (t, carrierHz, toneHz, index) =>
	Math.cos(2 * Math.PI * carrierHz * t + index * Math.sin(2 * Math.PI * toneHz * t));

/**
 * Return a small seeded random number generator (mulberry32) giving values
 * in 0..1, so demos with noise look the same in tests.
 * @param {number} seed any integer
 * @returns {() => number}
 */
export function seededRandom(seed) {
	let a = seed >>> 0; // private state of the generator, seen by nothing else
	return () => {
		a = (a + 0x6d2b79f5) >>> 0;
		let t = a;
		t = Math.imul(t ^ (t >>> 15), t | 1);
		t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
		return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
	};
}

/**
 * Return a normally distributed number from a 0..1 generator (Box–Muller).
 * @param {() => number} rand the generator
 */
export function gaussian(rand) {
	const u = Math.max(rand(), 1e-12);
	return Math.sqrt(-2 * Math.log(u)) * Math.cos(2 * Math.PI * rand());
}

/**
 * Return the points of a square M-QAM constellation, scaled so the average
 * symbol has power 1.
 * @param {number} m points: 4, 16, 64, 256, 1024 or 4096
 * @returns {{i: number, q: number, bits: number}[]} bits is the symbol's number
 */
export function qamPoints(m) {
	const side = Math.round(Math.sqrt(m));
	const levels = Array.from({ length: side }, (_, k) => 2 * k - side + 1);
	const avg = (2 * (m - 1)) / 3;
	const scale = 1 / Math.sqrt(avg);
	return levels.flatMap((q, row) =>
		levels.map((i, col) => ({ i: i * scale, q: q * scale, bits: row * side + col }))
	);
}

/**
 * Return the nearest constellation point to a received symbol.
 * @param {{i: number, q: number, bits: number}[]} points the constellation
 * @param {number} i received in-phase value
 * @param {number} q received quadrature value
 */
export function nearestPoint(points, i, q) {
	return points.reduce((best, p) =>
		(p.i - i) ** 2 + (p.q - q) ** 2 < (best.i - i) ** 2 + (best.q - q) ** 2 ? p : best
	);
}

/**
 * Return a simulated burst of received symbols with noise, and how many
 * were decoded wrongly.
 * @param {number} m constellation size
 * @param {number} snrDb signal-to-noise ratio
 * @param {number} count symbols to send
 * @param {() => number} rand random source
 * @returns {{received: {i: number, q: number, ok: boolean}[], errors: number}}
 */
export function simulateQam(m, snrDb, count, rand) {
	const points = qamPoints(m);
	const sigma = Math.sqrt(1 / fromDb(snrDb) / 2);
	const received = Array.from({ length: count }, () => {
		const sent = points[Math.floor(rand() * points.length)];
		const i = sent.i + gaussian(rand) * sigma;
		const q = sent.q + gaussian(rand) * sigma;
		return { i, q, ok: nearestPoint(points, i, q).bits === sent.bits };
	});
	return { received, errors: received.filter((r) => !r.ok).length };
}

/**
 * Return the magnitude of each frequency bin (0 .. n/2) of real samples,
 * scaled so a full-scale sine reads 1. A plain DFT: demos use at most a few
 * hundred points.
 * @param {number[]} x samples
 */
export function magnitudes(x) {
	const n = x.length;
	return Array.from({ length: Math.floor(n / 2) + 1 }, (_, k) => {
		let re = 0;
		let im = 0;
		for (let t = 0; t < n; t++) {
			re += x[t] * Math.cos((2 * Math.PI * k * t) / n);
			im -= x[t] * Math.sin((2 * Math.PI * k * t) / n);
		}
		return (Math.hypot(re, im) * (k === 0 ? 1 : 2)) / n;
	});
}

/**
 * Return a square wave built from its first odd harmonics, at time t.
 * @param {number} t time, in cycles of the fundamental
 * @param {number} harmonics how many odd harmonics to add (1 = a plain sine)
 */
export function squareFromHarmonics(t, harmonics) {
	let sum = 0;
	for (let k = 0; k < harmonics; k++) {
		const h = 2 * k + 1;
		sum += Math.sin(2 * Math.PI * h * t) / h;
	}
	return (4 / Math.PI) * sum;
}

/**
 * Return a sine after an amplifier with the given gain whose output cannot
 * swing past ±limit (it clips, as a real amplifier does at its supply).
 * @param {number} t time, in cycles
 * @param {number} gain voltage gain
 * @param {number} limit the largest output the amplifier can give
 */
export const clippedSine = (t, gain, limit) => Math.max(-limit, Math.min(limit, gain * Math.sin(2 * Math.PI * t)));

/**
 * Return the centre frequency in MHz of a 2.4 GHz Wi-Fi channel (1 to 14).
 * @param {number} ch channel number
 */
export const wifi24Mhz = (ch) => (ch === 14 ? 2484 : 2407 + 5 * ch);

/**
 * Return the centre frequency in MHz of a 5 GHz or 6 GHz Wi-Fi channel.
 * @param {number} ch channel number
 * @param {'5'|'6'} band which band the number belongs to
 */
export const wifiHighMhz = (ch, band) => (band === '6' ? 5950 + 5 * ch : 5000 + 5 * ch);

/**
 * Return the centre frequency in MHz of a Bluetooth Low Energy channel by
 * its channel index (0..39). Indexes 37, 38 and 39 are the advertising
 * channels, placed in the gaps between Wi-Fi channels 1, 6 and 11.
 * @param {number} index BLE channel index
 */
export function bleMhz(index) {
	if (index === 37) return 2402;
	if (index === 38) return 2426;
	if (index === 39) return 2480;
	return index <= 10 ? 2404 + 2 * index : 2428 + 2 * (index - 11);
}

/**
 * Return a frequency as short readable text, such as "162.55 MHz".
 * @param {number} hz the frequency
 */
export function formatHz(hz) {
	const units = [
		[1e12, 'THz'],
		[1e9, 'GHz'],
		[1e6, 'MHz'],
		[1e3, 'kHz']
	];
	const [div, unit] = units.find(([d]) => Math.abs(hz) >= d) ?? [1, 'Hz'];
	return `${Number((hz / div).toPrecision(6))} ${unit}`;
}

/**
 * Return a length as short readable text in metres or centimetres.
 * @param {number} metres the length
 */
export function formatLength(metres) {
	if (metres >= 1000) return `${Number((metres / 1000).toPrecision(4))} km`;
	if (metres >= 1) return `${Number(metres.toPrecision(4))} m`;
	if (metres >= 0.01) return `${Number((metres * 100).toPrecision(3))} cm`;
	if (metres >= 1e-6) return `${Number((metres * 1e6).toPrecision(3))} µm`;
	return `${Number((metres * 1e9).toPrecision(3))} nm`;
}

/**
 * Return a waterfall colour for a power level: dark blue for the noise
 * floor through cyan, yellow and red for the strongest signals.
 * @param {number} db the level
 * @param {number} lo level drawn darkest
 * @param {number} hi level drawn brightest
 * @returns {[number, number, number]} red, green, blue 0..255
 */
export function waterfallColor(db, lo, hi) {
	const x = Math.min(1, Math.max(0, (db - lo) / (hi - lo)));
	const stops = [
		[0, [8, 10, 40]],
		[0.35, [20, 70, 170]],
		[0.6, [30, 200, 210]],
		[0.8, [250, 230, 60]],
		[1, [240, 40, 30]]
	];
	const k = stops.findIndex(([at]) => at >= x);
	if (k <= 0) return /** @type {[number, number, number]} */ (stops[0][1]);
	const [a, ca] = stops[k - 1];
	const [b, cb] = stops[k];
	const f = (x - /** @type {number} */ (a)) / (/** @type {number} */ (b) - /** @type {number} */ (a));
	return /** @type {[number, number, number]} */ (
		/** @type {number[]} */ (ca).map((v, i) => Math.round(v + f * (/** @type {number[]} */ (cb)[i] - v)))
	);
}
