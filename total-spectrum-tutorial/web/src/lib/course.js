// The course: units, lessons, quizzes and sources (see spec.md, "Course").
// Lesson bodies are Svelte components in lessons/, keyed by the same id.

/** @typedef {'Beginner'|'Intermediate'|'Expert'} Level */
/** @typedef {{ q: string, choices: string[], answer: number, why: string }} Question */
/** @typedef {{ label: string, url: string }} Source */
/**
 * @typedef {{ id: string, title: string, level: Level, minutes: number, summary: string,
 *   experiments: string[], quiz: Question[], sources: Source[] }} Lesson
 */

const src = {
	fccGmrs: { label: 'FCC: General Mobile Radio Service', url: 'https://www.fcc.gov/wireless/bureau-divisions/mobility-division/general-mobile-radio-service-gmrs' },
	cfr95e: { label: '47 CFR Part 95 Subpart E (GMRS rules), eCFR', url: 'https://www.ecfr.gov/current/title-47/chapter-I/subchapter-D/part-95/subpart-E' },
	cfr1767: { label: '47 CFR 95.1767, GMRS power limits (Cornell LII)', url: 'https://www.law.cornell.edu/cfr/text/47/95.1767' },
	cfr15121: { label: '47 CFR 15.121, scanners and cellular bands (Cornell LII)', url: 'https://www.law.cornell.edu/cfr/text/47/15.121' },
	flScanner: { label: 'Florida Statutes 843.16 (radios in vehicles)', url: 'https://m.flsenate.gov/Statutes/843.16' },
	nwr: { label: 'NOAA Weather Radio All Hazards', url: 'https://www.weather.gov/nwr/' },
	itu: { label: 'ITU Radio Regulations, frequency band names (Article 2)', url: 'https://www.itu.int/pub/R-REG-RR' },
	nasaEm: { label: 'NASA Science: Introduction to the electromagnetic spectrum', url: 'https://science.nasa.gov/ems/01_intro/' },
	nistC: { label: 'NIST: speed of light in vacuum (CODATA)', url: 'https://physics.nist.gov/cgi-bin/cuu/Value?c' },
	arrl: { label: 'ARRL Antenna Book (reference for dipoles and ground planes)', url: 'https://www.arrl.org/arrl-antenna-book' },
	wifi7: { label: 'MathWorks: Overview of Wi-Fi 7 (IEEE 802.11be)', url: 'https://www.mathworks.com/help/wlan/ug/overview-of-wifi-7-or-ieee-802-11-be.html' },
	ieee80211: { label: 'IEEE 802.11 Working Group', url: 'https://www.ieee802.org/11/' },
	wfa: { label: 'Wi-Fi Alliance: Wi-Fi CERTIFIED 7', url: 'https://www.wi-fi.org/discover-wi-fi/wi-fi-certified-7' },
	bt6: { label: 'Bluetooth SIG: Bluetooth Core 6.0 feature overview', url: 'https://www.bluetooth.com/core-specification-6-feature-overview/' },
	btCore: { label: 'Bluetooth Core Specification', url: 'https://www.bluetooth.com/specifications/specs/core-specification/' },
	ariss: { label: 'ARISS: Amateur Radio on the International Space Station', url: 'https://www.ariss.org/' },
	spot: { label: 'NASA Spot the Station', url: 'https://spotthestation.nasa.gov/' },
	p25: { label: 'Project 25 Technology Interest Group', url: 'https://www.project25.org/' },
	rtlsdr: { label: 'RTL-SDR Blog: about RTL-SDR', url: 'https://www.rtl-sdr.com/about-rtl-sdr/' },
	sdrtrunk: { label: 'SDRTrunk (free trunking decoder)', url: 'https://github.com/DSheirer/sdrtrunk' },
	osmocom: { label: 'Osmocom rtl-sdr (rtl_tcp)', url: 'https://osmocom.org/projects/rtl-sdr/wiki' },
	shannon: { label: 'C. E. Shannon, "A Mathematical Theory of Communication" (1948)', url: 'https://people.math.harvard.edu/~ctm/home/text/others/shannon/entropy/entropy.pdf' },
	gps: { label: 'GPS.gov: GPS signals', url: 'https://www.gps.gov/technical/' },
	fcc5g: { label: 'FCC: 5G FAST Plan', url: 'https://www.fcc.gov/5G' },
	mygmrs: { label: 'myGMRS repeater directory', url: 'https://mygmrs.com/' }
};

/** @type {{ id: string, title: string, level: Level, blurb: string, lessons: string[] }[]} */
export const units = [
	{ id: 'foundations', title: 'Foundations', level: 'Beginner', blurb: 'What radio waves are, where they live, how we measure them, and who may use them.', lessons: ['waves', 'spectrum', 'decibels', 'rules'] },
	{ id: 'signals', title: 'Getting a signal across', level: 'Beginner', blurb: 'Putting a voice on a wave, launching it with an antenna, and how far it travels.', lessons: ['modulation', 'antennas', 'propagation'] },
	{ id: 'practice', title: 'Radios in practice', level: 'Intermediate', blurb: 'Repeaters, what is inside a receiver and a transmitter, digital radio, trunking, and your three receivers compared.', lessons: ['twoway', 'receivers', 'amplifiers', 'digital', 'trunking', 'sdr'] },
	{ id: 'wireless', title: 'The wireless world', level: 'Intermediate', blurb: 'Wi-Fi from 802.11b to Wi-Fi 7, Bluetooth, phones, GPS and satellites.', lessons: ['wifi', 'bluetooth', 'cellular'] },
	{ id: 'expert', title: 'Expert modules', level: 'Expert', blurb: 'Fourier, I/Q and software-defined radio, OFDM and MIMO, and full link budgets.', lessons: ['fourier', 'iq-sdr', 'ofdm-mimo', 'link-budget'] }
];

/** @type {Record<string, Lesson>} */
export const lessons = {
	waves: {
		id: 'waves', title: 'What a radio wave is', level: 'Beginner', minutes: 15,
		summary: 'Electric and magnetic fields that push each other along at the speed of light. Frequency and wavelength.',
		experiments: ['ws1040-noaa-wavelength', 'uv9g-fm-vs-gmrs'],
		sources: [src.nasaEm, src.nistC, src.nwr],
		quiz: [
			{ q: 'What is a radio wave made of?', choices: ['Moving air, like sound', 'Electric and magnetic fields that create each other', 'Tiny particles of metal from the antenna', 'Electrons flying through the air'], answer: 1, why: 'A changing electric field makes a magnetic field and vice versa, so the pair travels on its own, even through a vacuum.' },
			{ q: 'If frequency doubles, the wavelength…', choices: ['doubles', 'stays the same', 'halves', 'goes up four times'], answer: 2, why: 'λ = c ÷ f, and c is fixed, so twice the frequency means half the wavelength.' },
			{ q: 'Roughly how long is one wavelength at GMRS (462 MHz)?', choices: ['65 cm', '6.5 m', '6.5 cm', '650 m'], answer: 0, why: '299.79 ÷ 462.56 ≈ 0.648 m.' },
			{ q: 'How fast do radio waves travel through the air?', choices: ['About the speed of sound', 'About the speed of light', 'Faster than light', 'It depends on the transmitter power'], answer: 1, why: 'All electromagnetic waves travel at about 300,000 km/s in air. Power changes strength, not speed.' }
		]
	},
	spectrum: {
		id: 'spectrum', title: 'The spectrum map', level: 'Beginner', minutes: 15,
		summary: 'From 60 kHz time signals to 80 GHz car radar, and beyond into light and X-rays. Who uses which part, and why.',
		experiments: ['ws1040-band-tour', 'sdr-band-tour'],
		sources: [src.itu, src.nasaEm, src.cfr15121],
		quiz: [
			{ q: 'Which ITU band holds NOAA weather radio at 162 MHz?', choices: ['HF', 'VHF', 'UHF', 'SHF'], answer: 1, why: 'VHF runs from 30 to 300 MHz.' },
			{ q: 'Why can\'t a US scanner tune the 800 MHz cellular bands?', choices: ['They are too high', 'The FCC requires scanners to block them', 'Phones use light, not radio', 'The antenna is too short'], answer: 1, why: '47 CFR 15.121 requires scanning receivers to be unable to tune the cellular bands.' },
			{ q: 'Visible light and Wi-Fi are…', choices: ['completely different things', 'both electromagnetic waves, at very different frequencies', 'both sound waves', 'the same frequency'], answer: 1, why: 'Light is an electromagnetic wave about 100,000 times higher in frequency than 5 GHz Wi-Fi.' },
			{ q: 'Which service shares the 2.4 GHz band with Wi-Fi and Bluetooth?', choices: ['FM broadcast', 'Microwave ovens', 'GMRS', 'GPS'], answer: 1, why: '2.4 GHz is an ISM (industrial, scientific and medical) band; ovens leak a little energy around 2.45 GHz.' }
		]
	},
	decibels: {
		id: 'decibels', title: 'Decibels, watts and dBm', level: 'Beginner', minutes: 15,
		summary: 'Why radio people count in decibels, and how to add up gains and losses in your head.',
		experiments: ['uv9g-power-steps'],
		sources: [src.arrl],
		quiz: [
			{ q: '+3 dB means the power is about…', choices: ['3 times', 'doubled', 'halved', 'the same'], answer: 1, why: '10 × log10(2) ≈ 3.01 dB.' },
			{ q: 'What is 5 W in dBm?', choices: ['5 dBm', 'About 37 dBm', '50 dBm', '-37 dBm'], answer: 1, why: '10 × log10(5000 mW) ≈ 37 dBm.' },
			{ q: 'A 5 W radio feeds a cable that loses 2 dB into an antenna with 3 dB gain. The radiated power is about…', choices: ['36 dBm', '38 dBm', '42 dBm', '32 dBm'], answer: 1, why: '37 − 2 + 3 = 38 dBm. In decibels, gains and losses just add.' },
			{ q: 'Going from 0.5 W to 5 W is how many dB?', choices: ['4.5 dB', '10 dB', '20 dB', '5 dB'], answer: 1, why: 'Ten times the power is 10 dB.' }
		]
	},
	rules: {
		id: 'rules', title: 'Who may transmit where, and staying safe', level: 'Beginner', minutes: 15,
		summary: 'Your GMRS licence, the channel plan and power limits, what you may only listen to, and RF safety.',
		experiments: ['uv9g-gmrs-plan'],
		sources: [src.fccGmrs, src.cfr95e, src.cfr1767, src.cfr15121, src.flScanner],
		quiz: [
			{ q: 'Who can use your GMRS licence?', choices: ['Only you', 'You and your immediate family members', 'Anyone in your neighbourhood', 'Anyone you lend the radio to'], answer: 1, why: 'A GMRS licence covers the licensee and their immediate family members (47 CFR 95.1705).' },
			{ q: 'What is the most power allowed on GMRS channels 8–14 (467 MHz interstitials)?', choices: ['50 W', '5 W', '0.5 W ERP', '2 W'], answer: 2, why: '47 CFR 95.1767(c): 0.5 W ERP, handheld units only.' },
			{ q: 'How often must you say your call sign on GMRS?', choices: ['Never', 'At the end of a transmission or series, and at least every 15 minutes', 'Only on repeaters', 'Once a day'], answer: 1, why: '47 CFR 95.1751.' },
			{ q: 'With only a GMRS licence, the 2 m ham band is…', choices: ['fine to transmit on', 'receive only for you', 'illegal to listen to', 'part of GMRS'], answer: 1, why: 'Transmitting on amateur bands needs an amateur licence. Listening is fine.' }
		]
	},
	modulation: {
		id: 'modulation', title: 'How radio carries a voice: AM and FM', level: 'Beginner', minutes: 20,
		summary: 'A carrier on its own says nothing. Changing its strength (AM) or its frequency (FM) puts information on it.',
		experiments: ['ws1040-am-vs-fm', 'sdr-see-modulation'],
		sources: [src.arrl],
		quiz: [
			{ q: 'In FM, what does the voice change?', choices: ['The strength of the carrier', 'The frequency of the carrier', 'The length of the antenna', 'Nothing'], answer: 1, why: 'Frequency modulation swings the carrier\'s frequency up and down with the audio.' },
			{ q: 'Why does aviation still use AM?', choices: ['It is cheaper', 'Two stations transmitting together are both heard, instead of one hiding the other', 'FM is illegal there', 'AM goes faster'], answer: 1, why: 'FM\'s capture effect would let a strong station hide a weaker one; AM lets controllers notice both.' },
			{ q: 'An AM signal has sidebands. Where are they?', choices: ['Only at the carrier', 'Either side of the carrier, as far out as the highest audio frequency', 'At twice the carrier', 'Nowhere'], answer: 1, why: 'Each audio frequency appears above and below the carrier, so AM voice is twice the audio width.' },
			{ q: 'By Carson\'s rule, narrow FM with 2.5 kHz deviation and 3 kHz audio needs about…', choices: ['5.5 kHz', '11 kHz', '200 kHz', '2.5 kHz'], answer: 1, why: '2 × (2.5 + 3) = 11 kHz, which fits a 12.5 kHz channel.' }
		]
	},
	antennas: {
		id: 'antennas', title: 'Antennas, and why length matters', level: 'Beginner', minutes: 25,
		summary: 'How a wire launches a wave, why it works best at a half or a quarter wavelength, polarization, gain and SWR.',
		experiments: ['ws1040-polarization', 'ws1040-ground-plane', 'uv9g-antenna-hold'],
		sources: [src.arrl],
		quiz: [
			{ q: 'Why is a half-wave dipole about half a wavelength long?', choices: ['That is the cheapest length', 'At that length it resonates: currents and voltages build up in step with the wave', 'Shorter antennas do not work at all', 'It is required by law'], answer: 1, why: 'At resonance the antenna looks like a plain resistance to the radio and radiates efficiently.' },
			{ q: 'A quarter-wave whip for 462.6 MHz is about…', choices: ['15 cm', '1.5 m', '45 cm', '5 cm'], answer: 0, why: '0.648 m ÷ 4 × 0.95 ≈ 15.4 cm.' },
			{ q: 'An SWR of 1:1 means…', choices: ['all the power is reflected', 'the antenna matches the cable, nothing is reflected', 'the antenna is broken', 'the radio is off'], answer: 1, why: 'SWR 1 means no reflected power. At SWR 2, about 11% is reflected.' },
			{ q: 'Antenna "gain" means…', choices: ['the antenna adds power', 'it focuses power in some directions at the expense of others', 'it amplifies the signal with a battery', 'it lowers the noise'], answer: 1, why: 'An antenna has no power source; gain is concentration, like a lens.' }
		]
	},
	propagation: {
		id: 'propagation', title: 'How far signals go', level: 'Beginner', minutes: 20,
		summary: 'Spreading loss, the radio horizon, ground waves, skywaves, and what walls, trees and water do.',
		experiments: ['uv9g-range-test', 'ws1040-noaa-dx'],
		sources: [src.arrl, src.nwr],
		quiz: [
			{ q: 'In free space, doubling the distance costs about…', choices: ['1 dB', '3 dB', '6 dB', '20 dB'], answer: 2, why: 'Power spreads over an area that grows with distance squared: ¼ the power is −6 dB.' },
			{ q: 'Two handhelds 1.5 m above flat ground have a radio horizon of about…', choices: ['1 km', '10 km', '100 km', 'Unlimited'], answer: 1, why: '2 × 4.12 × √1.5 ≈ 10 km.' },
			{ q: 'Why do repeaters sit on towers and hills?', choices: ['Less rain up there', 'Height pushes the radio horizon out', 'It is required by law', 'Batteries last longer'], answer: 1, why: 'A 30 m tower has a horizon of about 23 km, versus 5 km for a handheld.' },
			{ q: 'Which bounces off the ionosphere to reach other continents?', choices: ['UHF GMRS', 'HF shortwave', '5 GHz Wi-Fi', 'ADS-B'], answer: 1, why: 'HF (3–30 MHz) can be refracted back to earth by the ionosphere; VHF and up mostly passes through.' }
		]
	},
	twoway: {
		id: 'twoway', title: 'Two-way radio: simplex, repeaters and tones', level: 'Intermediate', minutes: 20,
		summary: 'Taking turns on one frequency, how a repeater extends range, and what CTCSS and DCS tones really do.',
		experiments: ['uv9g-repeater', 'ws1040-gmrs-listen'],
		sources: [src.cfr95e, src.mygmrs],
		quiz: [
			{ q: 'A GMRS repeater on 462.675 MHz listens on…', choices: ['462.675 MHz', '467.675 MHz', '457.675 MHz', '462.700 MHz'], answer: 1, why: 'GMRS repeater inputs are 5 MHz above the output.' },
			{ q: 'What does a CTCSS tone do?', choices: ['Encrypts your voice', 'Opens a receiver\'s squelch only when the right tone is present', 'Makes the signal stronger', 'Changes the channel'], answer: 1, why: 'It is a sub-audible tone that acts like a key; others without the tone still hear you if they listen without it. It is not privacy.' },
			{ q: '"Simplex" means…', choices: ['radio to radio on one frequency', 'through a repeater', 'digital voice', 'two frequencies at once'], answer: 0, why: 'Simplex is direct, one frequency, taking turns.' },
			{ q: 'Before using someone\'s GMRS repeater you should…', choices: ['just key up', 'get the owner\'s permission', 'turn your power to maximum', 'use it only at night'], answer: 1, why: 'Most GMRS repeaters are privately owned; their owners set the rules.' }
		]
	},
	receivers: {
		id: 'receivers', title: 'Inside a receiver', level: 'Intermediate', minutes: 20,
		summary: 'Filters, amplifiers, the mixer and the superheterodyne idea; images, overload and squelch.',
		experiments: ['ws1040-attenuator'],
		sources: [src.arrl],
		quiz: [
			{ q: 'A superhet mixer converts the wanted signal to…', choices: ['audio directly', 'a fixed intermediate frequency where good filters can be built', 'a higher power', 'light'], answer: 1, why: 'Filtering at one fixed IF is much easier than at every tuned frequency.' },
			{ q: 'With a 10.7 MHz IF and the oscillator above, the image of 162.475 MHz is at…', choices: ['151.775 MHz', '183.875 MHz', '173.175 MHz', '162.475 MHz'], answer: 1, why: 'LO = 173.175 MHz; image = LO + IF = 183.875 MHz, 2 × IF above the wanted signal.' },
			{ q: 'An attenuator helps when…', choices: ['signals are too weak', 'a very strong nearby signal is overloading the receiver', 'the battery is low', 'never'], answer: 1, why: 'Cutting everything by 20 dB keeps the mixer out of overload, removing false signals.' },
			{ q: 'Squelch…', choices: ['amplifies weak signals', 'mutes the speaker when no signal is present', 'changes the frequency', 'is a type of antenna'], answer: 1, why: 'It silences the hiss you would otherwise hear between transmissions.' }
		]
	},
	amplifiers: {
		id: 'amplifiers', title: 'Amplifiers and transmitters', level: 'Intermediate', minutes: 20,
		summary: 'Gain, efficiency and amplifier classes; why overdriving makes harmonics and splatter, and why filters matter.',
		experiments: ['ws1040-harmonic'],
		sources: [src.arrl],
		quiz: [
			{ q: 'Clipping an amplifier\'s output adds…', choices: ['nothing', 'harmonics: energy at multiples of the frequency', 'more battery life', 'a lower frequency only'], answer: 1, why: 'Flattened peaks are no longer a pure sine, and the difference shows up as harmonics.' },
			{ q: 'Why can FM transmitters use efficient class C amplifiers but AM transmitters need linear ones?', choices: ['FM carries no information in its amplitude', 'Class C is louder', 'AM is digital', 'FM is lower frequency'], answer: 0, why: 'FM\'s strength is constant, so distortion of the amplitude does not matter; AM\'s information is in its amplitude.' },
			{ q: 'A 5 W transmitter draws 10 W from its battery. Its efficiency is…', choices: ['5%', '50%', '200%', '100%'], answer: 1, why: '5 ÷ 10 = 50%. The other 5 W becomes heat.' },
			{ q: 'What removes a transmitter\'s harmonics?', choices: ['The microphone', 'A low-pass filter after the final amplifier', 'The squelch', 'The battery'], answer: 1, why: 'It passes the wanted frequency and blocks multiples of it.' }
		]
	},
	digital: {
		id: 'digital', title: 'Digital modulation: bits on a wave', level: 'Intermediate', minutes: 25,
		summary: 'ASK, FSK, PSK and QAM; symbols, constellations, and why noise limits how many bits each symbol can carry.',
		experiments: ['ws1040-p25'],
		sources: [src.p25, src.wifi7],
		quiz: [
			{ q: 'How many bits does one 256-QAM symbol carry?', choices: ['256', '8', '16', '2'], answer: 1, why: 'log2(256) = 8.' },
			{ q: 'Why does Wi-Fi 7\'s 4096-QAM only work close to the router?', choices: ['It is illegal far away', 'Its points sit so close together that it needs a very high signal-to-noise ratio', 'It uses more power', 'It only works at 2.4 GHz'], answer: 1, why: 'Dense constellations need a clean signal; farther away, Wi-Fi falls back to sparser ones.' },
			{ q: 'P25 Phase I voice uses…', choices: ['wide FM', '4-level FSK (C4FM) at 4800 symbols per second', 'AM', 'OFDM'], answer: 1, why: 'Four frequency levels, 2 bits per symbol, 9600 bits per second in a 12.5 kHz channel.' },
			{ q: 'On a constellation diagram, noise makes the points…', choices: ['move to the centre', 'spread into fuzzy clouds', 'disappear', 'double'], answer: 1, why: 'Each received symbol lands near, not on, its ideal point; when clouds overlap, errors happen.' }
		]
	},
	trunking: {
		id: 'trunking', title: 'Trunked radio and talkgroups', level: 'Intermediate', minutes: 20,
		summary: 'How a control channel shares a few frequencies among many groups, and how your scanner follows along.',
		experiments: ['ws1040-trunk-follow', 'sdr-control-channel'],
		sources: [src.p25, src.flScanner],
		quiz: [
			{ q: 'What does a trunked system\'s control channel do?', choices: ['Carries voice', 'Tells radios which voice channel each talkgroup should use', 'Jams other radios', 'Sends the weather'], answer: 1, why: 'Radios request and receive channel grants on it.' },
			{ q: 'A talkgroup is…', choices: ['one frequency', 'a group of users who hear each other, whatever channel is assigned', 'an encryption key', 'a kind of antenna'], answer: 1, why: 'Talkgroups replace fixed frequencies with groups the system routes.' },
			{ q: 'If a talkgroup is encrypted, your scanner should…', choices: ['decrypt it', 'stay silent; listening to encrypted traffic is not possible or permitted', 'get louder', 'switch to AM'], answer: 1, why: 'Encryption is meant to keep you out; leave it alone.' },
			{ q: 'Why trunk at all?', choices: ['To make radios heavier', 'Few channels can serve many groups because they rarely all talk at once', 'It is louder', 'It avoids licences'], answer: 1, why: 'The same reason a few phone lines can serve many people.' }
		]
	},
	sdr: {
		id: 'sdr', title: 'Your three receivers compared', level: 'Intermediate', minutes: 20,
		summary: 'What the WS1040, the UV-9G and an RTL-SDR can each hear and decode, and how to use the Spectrum Lab.',
		experiments: ['sdr-gmrs-keyup', 'sdr-adsb', 'ws1040-sweeper'],
		sources: [src.rtlsdr, src.osmocom, src.sdrtrunk, src.cfr15121],
		quiz: [
			{ q: 'Which of the three can show a 2 MHz slice of spectrum at once?', choices: ['WS1040', 'UV-9G', 'RTL-SDR', 'None'], answer: 2, why: 'The SDR digitises a whole slice; the scanner and radio listen to one channel at a time.' },
			{ q: 'Which can transmit?', choices: ['The RTL-SDR', 'The WS1040', 'The UV-9G', 'All three'], answer: 2, why: 'The RTL-SDR and the WS1040 are receive only.' },
			{ q: 'To follow a P25 Phase II system with an RTL-SDR you would use…', choices: ['the dongle alone', 'a decoder program such as SDRTrunk', 'a longer antenna', 'nothing; it is impossible'], answer: 1, why: 'The dongle provides raw samples; software does the decoding.' },
			{ q: 'Why keep the UV-9G a few metres from the dongle when you key up?', choices: ['To be polite', 'A strong signal right beside it overloads the receiver and shows false signals', 'It is the law', 'The waterfall gets dark'], answer: 1, why: 'Even 0.5 W a few centimetres away is far stronger than the dongle is built for.' }
		]
	},
	wifi: {
		id: 'wifi', title: 'Wi-Fi from 802.11b to Wi-Fi 7', level: 'Intermediate', minutes: 30,
		summary: 'Bands, channels and channel widths; OFDM and OFDMA; what Wi-Fi 6 added; what Wi-Fi 7 adds (320 MHz, 4096-QAM, multi-link).',
		experiments: ['computer-wifi-scan'],
		sources: [src.wifi7, src.ieee80211, src.wfa],
		quiz: [
			{ q: 'What is the widest channel Wi-Fi 7 can use?', choices: ['80 MHz', '160 MHz', '320 MHz', '1 GHz'], answer: 2, why: '802.11be adds 320 MHz channels, in the 6 GHz band.' },
			{ q: 'Multi-Link Operation (MLO) in Wi-Fi 7 lets a device…', choices: ['use several bands or channels at the same time or switch between them instantly', 'connect to two homes', 'transmit more power', 'skip encryption'], answer: 0, why: 'One logical link spread over 2.4, 5 and 6 GHz radios improves speed and latency.' },
			{ q: 'Which 2.4 GHz channels do not overlap in the US?', choices: ['1, 2, 3', '1, 6, 11', '3, 7, 11', 'All of them'], answer: 1, why: 'Channels are 5 MHz apart but about 20 MHz wide.' },
			{ q: 'OFDMA, introduced with Wi-Fi 6, lets an access point…', choices: ['serve several devices in one transmission by giving each a share of the subcarriers', 'transmit light', 'use AM', 'avoid antennas'], answer: 0, why: 'Resource units split a channel among users, cutting waiting time when many devices talk.' }
		]
	},
	bluetooth: {
		id: 'bluetooth', title: 'Bluetooth and Bluetooth Low Energy', level: 'Intermediate', minutes: 20,
		summary: 'Frequency hopping, BLE\'s 40 channels and 3 advertising channels, LE Audio, and Bluetooth 6.0 Channel Sounding.',
		experiments: ['computer-ble-scan'],
		sources: [src.btCore, src.bt6],
		quiz: [
			{ q: 'How many channels does Bluetooth Low Energy use?', choices: ['79', '40', '3', '11'], answer: 1, why: '40 channels 2 MHz apart, 3 of them for advertising.' },
			{ q: 'Why are BLE\'s advertising channels at 2402, 2426 and 2480 MHz?', choices: ['They sit in the gaps around Wi-Fi channels 1, 6 and 11', 'Those are the loudest', 'They are licensed', 'Random choice'], answer: 0, why: 'Placing them between busy Wi-Fi channels makes discovery more reliable.' },
			{ q: 'Classic Bluetooth avoids interference by…', choices: ['hopping 1600 times a second across 79 channels', 'using more power', 'using AM', 'using light'], answer: 0, why: 'A bad channel costs only a fraction of a millisecond.' },
			{ q: 'Bluetooth 6.0 Channel Sounding measures…', choices: ['distance between two devices, using phase and round-trip timing', 'room temperature', 'battery charge', 'Wi-Fi speed'], answer: 0, why: 'Phase-Based Ranging and Round-Trip Timing give secure fine ranging (Bluetooth SIG).' }
		]
	},
	cellular: {
		id: 'cellular', title: 'Phones, GPS and satellites', level: 'Intermediate', minutes: 20,
		summary: 'Cells and frequency reuse, 4G and 5G bands, GPS signals below the noise, and hearing the ISS.',
		experiments: ['ws1040-iss'],
		sources: [src.fcc5g, src.gps, src.ariss, src.spot, src.cfr15121],
		quiz: [
			{ q: 'Why does 5G millimetre wave have such short range?', choices: ['Low power', 'Short waves are blocked by walls, leaves and even hands, and lose more into small antennas', 'It is AM', 'Satellites block it'], answer: 1, why: 'Diffraction around obstacles is poor at 24+ GHz.' },
			{ q: 'GPS L1 is at…', choices: ['1575.42 MHz', '162.55 MHz', '2.4 GHz', '88 MHz'], answer: 0, why: 'GPS signals arrive below the noise floor and are recovered with known spreading codes.' },
			{ q: 'The ISS voice downlink at 145.800 MHz shifts by about how much during a pass?', choices: ['0 Hz', '±3.5 kHz', '±1 MHz', '±50 kHz'], answer: 1, why: 'Doppler: 145.8 MHz × 7.66 km/s ÷ c ≈ 3.7 kHz at most.' },
			{ q: 'Frequency reuse in cellular means…', choices: ['the same frequencies are used again in cells far enough apart', 'every phone has its own frequency', 'phones share Wi-Fi', 'nothing'], answer: 0, why: 'Small cells and low power let a city reuse the same spectrum many times.' }
		]
	},
	fourier: {
		id: 'fourier', title: 'Signals in time and frequency', level: 'Expert', minutes: 25,
		summary: 'Fourier\'s idea that any signal is a sum of sines; spectra, bandwidth, and why sharp edges splatter.',
		experiments: ['ws1040-sweeper'],
		sources: [src.arrl],
		quiz: [
			{ q: 'A square wave contains…', choices: ['only its fundamental', 'its fundamental plus odd harmonics', 'only even harmonics', 'no sines at all'], answer: 1, why: '1, 1/3, 1/5, 1/7… of the fundamental at 1, 3, 5, 7 times its frequency.' },
			{ q: 'Sharper edges in a signal need…', choices: ['less bandwidth', 'more bandwidth', 'lower power', 'AM'], answer: 1, why: 'Fast changes are made of high-frequency components.' },
			{ q: 'An FFT turns…', choices: ['samples in time into amplitudes at frequencies', 'audio into light', 'digital into analogue', 'power into dB'], answer: 0, why: 'The Spectrum Lab runs a 1024-point FFT ten times a second.' },
			{ q: 'The frequency resolution of a 1024-point FFT at 2.048 MS/s is…', choices: ['1 kHz', '2 kHz', '2 MHz', '1 Hz'], answer: 1, why: '2.048 MHz ÷ 1024 = 2 kHz per bin.' }
		]
	},
	'iq-sdr': {
		id: 'iq-sdr', title: 'I/Q signals and software-defined radio', level: 'Expert', minutes: 25,
		summary: 'Complex samples, why you need both I and Q, sampling and Nyquist, and how an RTL-SDR turns radio into numbers.',
		experiments: ['sdr-iq-centre'],
		sources: [src.rtlsdr, src.osmocom],
		quiz: [
			{ q: 'Why does an SDR need both I and Q?', choices: ['To tell signals above the centre from those below it', 'For stereo', 'To double the power', 'It does not'], answer: 0, why: 'A single real signal can\'t distinguish +f from −f; the 90°-shifted Q can.' },
			{ q: 'With complex I/Q sampling at 2.4 MS/s, the slice you can see is about…', choices: ['1.2 MHz', '2.4 MHz', '4.8 MHz', '24 MHz'], answer: 1, why: 'Complex sampling shows the full sample rate in width, centred on the tuned frequency.' },
			{ q: 'An RTL-SDR\'s converter has 8 bits. Its dynamic range is roughly…', choices: ['8 dB', '48 dB', '96 dB', '200 dB'], answer: 1, why: 'About 6 dB per bit: strong signals nearby limit how weak a signal you can see.' },
			{ q: 'The "DC spike" at the centre of many SDR displays is…', choices: ['a real station', 'the receiver\'s own offset at zero frequency', 'GPS', 'a harmonic'], answer: 1, why: 'Small DC offsets in I and Q appear at 0 Hz, the centre of the display.' }
		]
	},
	'ofdm-mimo': {
		id: 'ofdm-mimo', title: 'OFDM, OFDMA and MIMO', level: 'Expert', minutes: 30,
		summary: 'Thousands of slow subcarriers instead of one fast one, sharing them among users, and many antennas making many streams.',
		experiments: ['computer-wifi-scan'],
		sources: [src.wifi7, src.shannon, src.ieee80211],
		quiz: [
			{ q: 'Why split a channel into many narrow subcarriers?', choices: ['Each slow subcarrier shrugs off echoes (multipath) that would smear one fast signal', 'It is louder', 'It saves antennas', 'For AM compatibility'], answer: 0, why: 'Long symbols plus a guard interval absorb reflections.' },
			{ q: 'Shannon\'s limit grows directly with…', choices: ['bandwidth', 'antenna length', 'frequency', 'the number of users'], answer: 0, why: 'C = B log2(1 + SNR): double B, double C; doubling SNR adds only about 1 bit/s/Hz.' },
			{ q: 'MIMO multiplies capacity by…', choices: ['sending independent streams from several antennas that the receiver separates using their different paths', 'raising power', 'using AM', 'lowering frequency'], answer: 0, why: 'Up to one stream per antenna pair, when the paths are different enough.' },
			{ q: 'Preamble puncturing (Wi-Fi 7) lets a device…', choices: ['use a wide channel even when part of it is busy, by skipping that part', 'skip encryption', 'transmit light', 'reduce latency to zero'], answer: 0, why: 'Before, one busy 20 MHz piece could force a much narrower channel.' }
		]
	},
	'link-budget': {
		id: 'link-budget', title: 'Noise, sensitivity and link budgets', level: 'Expert', minutes: 25,
		summary: 'Thermal noise, noise figure and required SNR set a receiver\'s limit. Put it all together to predict range.',
		experiments: ['uv9g-predict-range'],
		sources: [src.arrl],
		quiz: [
			{ q: 'Thermal noise at room temperature is about…', choices: ['−174 dBm per hertz of bandwidth', '0 dBm', '−50 dBm per hertz', '+30 dBm'], answer: 0, why: 'kT at 290 K; multiply by bandwidth (add 10 log10 B).' },
			{ q: 'Halving a receiver\'s bandwidth improves sensitivity by about…', choices: ['0 dB', '3 dB', '6 dB', '10 dB'], answer: 1, why: 'Half the bandwidth admits half the noise.' },
			{ q: 'A link has 15 dB of margin. Moving to twice the distance in free space leaves…', choices: ['15 dB', '9 dB', '0 dB', '12 dB'], answer: 1, why: 'Doubling distance costs 6 dB.' },
			{ q: 'Noise figure describes…', choices: ['how much noise the receiver itself adds', 'the antenna length', 'the transmitter power', 'the battery'], answer: 0, why: 'A 6 dB noise figure means the receiver is 6 dB noisier than a perfect one.' }
		]
	}
};

/**
 * Return every lesson in course order.
 * @returns {Lesson[]}
 */
export const courseOrder = () => units.flatMap((u) => u.lessons.map((id) => lessons[id]));

/**
 * Return the lessons just before and after one, for the pager.
 * @param {string} id the lesson's id
 */
export function neighbours(id) {
	const all = courseOrder();
	const i = all.findIndex((l) => l.id === id);
	return { prev: i > 0 ? all[i - 1] : null, next: i >= 0 && i < all.length - 1 ? all[i + 1] : null };
}

/**
 * Return the unit a lesson belongs to.
 * @param {string} id the lesson's id
 */
export const unitOf = (id) => units.find((u) => u.lessons.includes(id)) ?? null;
