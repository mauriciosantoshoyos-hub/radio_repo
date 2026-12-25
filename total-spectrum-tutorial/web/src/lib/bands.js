// Reference data for the spectrum chart and device comparisons (see spec.md,
// "Course content"). Frequencies are in hertz. Sources are listed in the
// lessons that use them.

/** ITU radio band names, 3 kHz to 300 GHz. */
export const ituBands = [
	{ name: 'VLF', lo: 3e3, hi: 30e3, long: 'Very low frequency' },
	{ name: 'LF', lo: 30e3, hi: 300e3, long: 'Low frequency' },
	{ name: 'MF', lo: 300e3, hi: 3e6, long: 'Medium frequency' },
	{ name: 'HF', lo: 3e6, hi: 30e6, long: 'High frequency (shortwave)' },
	{ name: 'VHF', lo: 30e6, hi: 300e6, long: 'Very high frequency' },
	{ name: 'UHF', lo: 300e6, hi: 3e9, long: 'Ultra high frequency' },
	{ name: 'SHF', lo: 3e9, hi: 30e9, long: 'Super high frequency (microwave)' },
	{ name: 'EHF', lo: 30e9, hi: 300e9, long: 'Extremely high frequency (millimetre wave)' }
];

/** The whole electromagnetic spectrum, for the "beyond radio" view. */
export const emRegions = [
	{ name: 'Radio', lo: 3e3, hi: 300e9 },
	{ name: 'Infrared', lo: 300e9, hi: 400e12 },
	{ name: 'Visible light', lo: 400e12, hi: 790e12 },
	{ name: 'Ultraviolet', lo: 790e12, hi: 30e15 },
	{ name: 'X-rays', lo: 30e15, hi: 30e18 },
	{ name: 'Gamma rays', lo: 30e18, hi: 3e21 }
];

/**
 * Services the chart marks. listen says which of M's receivers can hear it:
 * a subset of 'ws1040', 'uv9g' and 'sdr'.
 */
export const services = [
	{ name: 'WWVB time signal', lo: 60e3, hi: 60e3, listen: [], note: 'NIST station in Colorado that sets "atomic" clocks; LF waves hug the ground across the US.' },
	{ name: 'AM broadcast', lo: 530e3, hi: 1700e3, listen: [], note: 'Amplitude modulation, 10 kHz channels. Ground wave by day, skywave at night.' },
	{ name: 'Shortwave broadcast', lo: 3e6, hi: 30e6, listen: [], note: 'Bounces off the ionosphere to reach other continents. An RTL-SDR needs direct sampling or an upconverter for HF.' },
	{ name: 'CB radio', lo: 26.965e6, hi: 27.405e6, listen: ['ws1040', 'sdr'], note: '40 AM channels, licence-free in the US (FCC Part 95 Subpart D).' },
	{ name: 'FM broadcast', lo: 88e6, hi: 108e6, listen: ['uv9g', 'sdr'], note: 'Wide FM, 200 kHz channels. The UV-9G has a built-in FM broadcast receiver.' },
	{ name: 'Aircraft (airband)', lo: 118e6, hi: 137e6, listen: ['ws1040', 'sdr'], note: 'Pilots and towers use AM so two stations talking at once are both heard.' },
	{ name: '2 m amateur', lo: 144e6, hi: 148e6, listen: ['ws1040', 'uv9g', 'sdr'], note: 'Ham band; the ISS voice downlink is 145.800 MHz. Transmitting needs an amateur licence.' },
	{ name: 'Marine VHF', lo: 156e6, hi: 162.025e6, listen: ['ws1040', 'uv9g', 'sdr'], note: 'Boats; channel 16 (156.800 MHz) is the calling and distress channel.' },
	{ name: 'NOAA Weather Radio', lo: 162.4e6, hi: 162.55e6, listen: ['ws1040', 'uv9g', 'sdr'], note: 'Seven channels of continuous weather broadcasts, narrow FM.' },
	{ name: '70 cm amateur', lo: 420e6, hi: 450e6, listen: ['ws1040', 'uv9g', 'sdr'], note: 'Ham band. Receive only without an amateur licence.' },
	{ name: 'FRS / GMRS', lo: 462.55e6, hi: 467.725e6, listen: ['ws1040', 'uv9g', 'sdr'], note: 'Your GMRS licence lets you transmit here under FCC Part 95 Subpart E.' },
	{ name: 'Public safety 700/800 MHz', lo: 764e6, hi: 869e6, listen: ['ws1040', 'sdr'], note: 'Trunked P25 systems such as Florida SLERS and county systems.' },
	{ name: 'Cellular low band', lo: 617e6, hi: 960e6, listen: [], note: 'US law (47 CFR 15.121) bars scanners from tuning the 800 MHz cellular bands.' },
	{ name: 'ADS-B aircraft beacons', lo: 1090e6, hi: 1090e6, listen: ['sdr'], note: 'Planes broadcast position and altitude; an RTL-SDR with dump1090 decodes them.' },
	{ name: 'GPS L1', lo: 1575.42e6, hi: 1575.42e6, listen: [], note: 'Satellite signals arrive below the noise floor; spread-spectrum codes dig them out.' },
	{ name: 'Wi-Fi and Bluetooth 2.4 GHz', lo: 2400e6, hi: 2483.5e6, listen: [], note: 'The 2.4 GHz ISM band, shared with microwave ovens (about 2.45 GHz).' },
	{ name: 'Cellular C-band 5G', lo: 3.7e9, hi: 3.98e9, listen: [], note: 'Mid-band 5G: more bandwidth than low band, shorter reach.' },
	{ name: 'Wi-Fi 5 GHz', lo: 5.15e9, hi: 5.895e9, listen: [], note: 'More, wider channels than 2.4 GHz; walls absorb more.' },
	{ name: 'Wi-Fi 6 GHz', lo: 5.925e9, hi: 7.125e9, listen: [], note: '1200 MHz of new spectrum for Wi-Fi 6E and Wi-Fi 7; room for 320 MHz channels.' },
	{ name: 'Satellite TV (Ku band)', lo: 10.7e9, hi: 12.7e9, listen: [], note: 'Dishes focus weak signals from geostationary satellites.' },
	{ name: '5G millimetre wave', lo: 24.25e9, hi: 47e9, listen: [], note: 'Huge bandwidth, very short range; blocked by walls and even hands.' },
	{ name: 'Car radar', lo: 76e9, hi: 81e9, listen: [], note: 'Adaptive cruise control and collision warning.' }
];

/** What each of M's receivers can do (see the Spectrum Lab lesson). */
export const devices = {
	ws1040: { name: 'Whistler WS1040', ranges: [[25e6, 1300e6]], note: 'About 25 to 1300 MHz with gaps (the manual lists them); the US cellular bands are blocked by law.' },
	uv9g: { name: 'Baofeng UV-9G', ranges: [[88e6, 108e6], [130e6, 180e6], [400e6, 521e6]], note: 'Receives 130–180 and 400–521 MHz plus FM broadcast; transmits, and you may transmit on GMRS only.' },
	sdr: { name: 'RTL-SDR', ranges: [[24e6, 1766e6]], note: 'About 24 to 1766 MHz with the common R820T2 or R828D tuner; HF needs direct sampling or an upconverter. Receive only.' }
};

/**
 * Return the services whose frequencies fall at least partly inside a range.
 * @param {number} lo lowest frequency of interest
 * @param {number} hi highest frequency of interest
 */
export const servicesBetween = (lo, hi) => services.filter((s) => s.hi >= lo && s.lo <= hi);

/**
 * Return whether a device can tune a frequency, from its listed ranges.
 * @param {keyof typeof devices} key which device
 * @param {number} hz the frequency
 */
export const canTune = (key, hz) => devices[key].ranges.some(([lo, hi]) => hz >= lo && hz <= hi);

/** GMRS channels (47 CFR 95.1763 and 95.1767). watts is the most allowed. */
export const gmrs = [
	...[462.5625, 462.5875, 462.6125, 462.6375, 462.6625, 462.6875, 462.7125].map((mhz, i) => ({
		ch: String(i + 1), mhz, group: '462 MHz interstitial', watts: '5 W ERP', width: '20 kHz', repeater: false
	})),
	...[467.5625, 467.5875, 467.6125, 467.6375, 467.6625, 467.6875, 467.7125].map((mhz, i) => ({
		ch: String(i + 8), mhz, group: '467 MHz interstitial', watts: '0.5 W ERP (handheld only)', width: '12.5 kHz', repeater: false
	})),
	...[462.55, 462.575, 462.6, 462.625, 462.65, 462.675, 462.7, 462.725].map((mhz, i) => ({
		ch: String(i + 15), mhz, group: '462 MHz main', watts: '50 W', width: '20 kHz', repeater: false
	})),
	...[462.55, 462.575, 462.6, 462.625, 462.65, 462.675, 462.7, 462.725].map((mhz, i) => ({
		ch: `${i + 15}R`, mhz, inputMhz: mhz + 5, group: 'Repeater pair', watts: '50 W', width: '20 kHz', repeater: true
	}))
];
