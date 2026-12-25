// Pure helpers for the Spectrum Lab page (see spec.md, "Spectrum Lab").

/** Quick tunings offered on the Spectrum Lab, in hertz. */
export const sdrPresets = [
	{ label: 'FM broadcast', center_hz: 97_900_000 },
	{ label: 'Aircraft', center_hz: 124_350_000 },
	{ label: '2 m / ISS', center_hz: 145_800_000 },
	{ label: 'NOAA weather', center_hz: 162_475_000 },
	{ label: 'GMRS', center_hz: 462_637_500 },
	{ label: '800 MHz P25', center_hz: 851_212_500 },
	{ label: 'ADS-B', center_hz: 1_090_000_000 }
];

/**
 * Return the frequency in hertz at the middle of display bin index.
 * @param {number} index bin, 0 at the left
 * @param {number} bins number of bins in the frame
 * @param {number} centerHz centre frequency of the frame
 * @param {number} rateHz sample rate, which is the width shown
 */
export const binHz = (index, bins, centerHz, rateHz) => centerHz - rateHz / 2 + ((index + 0.5) / bins) * rateHz;

/**
 * Return the strongest bin of a frame, ignoring the centre bins where many
 * dongles show a "DC spike" that is not a real signal.
 * @param {number[]} tenths levels in tenths of a dB
 * @returns {{index: number, db: number}}
 */
export function peakBin(tenths) {
	const mid = tenths.length / 2;
	return tenths.reduce(
		(best, v, i) => (Math.abs(i - mid) <= 1 || v <= best.db * 10 ? best : { index: i, db: v / 10 }),
		{ index: 0, db: -Infinity }
	);
}

/**
 * Return the median level of a frame in dB: a good estimate of the noise floor.
 * @param {number[]} tenths levels in tenths of a dB
 */
export function noiseFloor(tenths) {
	const sorted = [...tenths].sort((a, b) => a - b);
	return sorted.length ? sorted[Math.floor(sorted.length / 2)] / 10 : 0;
}

/**
 * Return the settings to send for a tuning request, from what the form holds.
 * @param {'demo'|'rtl'} source where samples come from
 * @param {number} mhz centre frequency typed, in MHz
 * @param {number} rateHz sample rate picked
 * @param {boolean} autoGain whether the dongle sets its own gain
 * @param {number} gainDb manual gain in dB
 */
export const tuning = (source, mhz, rateHz, autoGain, gainDb) => ({
	source,
	center_hz: Math.round(mhz * 1e6),
	rate_hz: rateHz,
	gain_tenths: autoGain ? -1 : Math.round(gainDb * 10)
});
