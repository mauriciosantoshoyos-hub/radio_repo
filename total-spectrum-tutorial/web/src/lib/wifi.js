// Wi-Fi generations for the Wi-Fi lesson's table. Rates are the standards'
// theoretical top PHY rates, not what a home network sees. Sources: IEEE
// 802.11 standards; MathWorks "Overview of Wi-Fi 7 (IEEE 802.11be)";
// Wi-Fi Alliance generation names.
export const wifiGenerations = [
	{ name: '(none)', std: '802.11b', year: 1999, bands: '2.4', width: 22, qam: 'CCK/DSSS', rate: '11 Mb/s' },
	{ name: '(none)', std: '802.11a', year: 1999, bands: '5', width: 20, qam: '64-QAM', rate: '54 Mb/s' },
	{ name: '(none)', std: '802.11g', year: 2003, bands: '2.4', width: 20, qam: '64-QAM', rate: '54 Mb/s' },
	{ name: 'Wi-Fi 4', std: '802.11n', year: 2009, bands: '2.4, 5', width: 40, qam: '64-QAM', rate: '600 Mb/s' },
	{ name: 'Wi-Fi 5', std: '802.11ac', year: 2013, bands: '5', width: 160, qam: '256-QAM', rate: '6.9 Gb/s' },
	{ name: 'Wi-Fi 6 / 6E', std: '802.11ax', year: 2019, bands: '2.4, 5 (6 for 6E)', width: 160, qam: '1024-QAM', rate: '9.6 Gb/s' },
	{ name: 'Wi-Fi 7', std: '802.11be', year: 2024, bands: '2.4, 5, 6', width: 320, qam: '4096-QAM', rate: '46 Gb/s' }
];
