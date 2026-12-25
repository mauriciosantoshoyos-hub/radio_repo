// Hands-on experiments with M's own equipment (see spec.md, "Experiments").
// Every experiment is legal for a GMRS licensee who holds no amateur licence:
// receive-only except where it says it transmits on GMRS, within Part 95E.

export const DEVICES = /** @type {const} */ (['WS1040', 'UV-9G', 'RTL-SDR', 'Computer']);

/** Safety and legal lines that several experiments share. */
export const rules = {
	gmrsId: 'Say your GMRS call sign at the end of each transmission (or series) and at least every 15 minutes (47 CFR 95.1751).',
	gmrsShort: 'Pick a channel nobody is using, listen first, keep it short, and never transmit on a channel or repeater someone is talking on.',
	antenna: 'Never transmit without an antenna on the UV-9G: the power has nowhere to go and can damage the radio.',
	exposure: 'When transmitting, hold the radio upright with the antenna a few centimetres from your face, and not near your eyes, as the manual says.',
	overload: 'Use low power (0.5 W) and keep the transmitting radio a few metres from the receiver; a strong signal right next to a scanner or dongle overloads it.',
	florida: 'Florida law (s. 843.16) bars radios tuned to police and fire frequencies in a vehicle or business unless you are exempt (an amateur licence exempts you; GMRS does not). Do these at home.',
	receiveOnly: 'Receive only. Listening is legal; you are not licensed to transmit here.',
	noDecrypt: 'Encrypted talkgroups stay silent on purpose. Never try to decode or get around encryption.'
};

/**
 * @typedef {{
 *   id: string, device: typeof DEVICES[number], title: string, transmits?: boolean,
 *   goal: string, steps: string[], safety?: string[], sdr?: { preset: number, keyup?: boolean }
 * }} Experiment
 */

/** @type {Experiment[]} */
export const experiments = [
	{
		id: 'ws1040-noaa-wavelength',
		device: 'WS1040',
		title: 'Hear a 1.84 m wave',
		goal: 'Tune the NOAA weather channels and connect what you hear to a wavelength you can measure with a tape.',
		steps: [
			'Use the scanner\'s weather (WX) mode, or the NOAA channels the WS1040 Programmer can load, and find the strongest NOAA station.',
			'Note its frequency, for example 162.475 MHz, and work out λ = 299.79 ÷ 162.475 ≈ 1.845 m. Use the calculator above to check.',
			'Lay a tape measure on the floor at that length. That is the distance between two crests of the wave you are hearing.',
			'Write the station, frequency and wavelength in your notebook below.'
		],
		safety: [rules.receiveOnly]
	},
	{
		id: 'uv9g-fm-vs-gmrs',
		device: 'UV-9G',
		title: 'Two bands, two wavelengths',
		goal: 'Compare a broadcast FM station with a GMRS channel and see why one antenna cannot be perfect for both.',
		steps: [
			'Turn on the UV-9G\'s FM radio (the FM broadcast receiver) and tune a local station, for example 97.9 MHz. Its wavelength is about 3.06 m.',
			'Switch back to GMRS channel 1 (462.5625 MHz, about 0.65 m). The same 17 cm antenna is about a quarter wave at GMRS but a tiny fraction of a wave at FM broadcast.',
			'Notice that FM broadcast still sounds fine: broadcast stations are so strong that a poor antenna is enough.'
		],
		safety: [rules.receiveOnly]
	},
	{
		id: 'ws1040-band-tour',
		device: 'WS1040',
		title: 'A tour of the spectrum',
		goal: 'Find real services from the spectrum map with the scanner\'s Service Search.',
		steps: [
			'Use Service Search for Air (aircraft, 118–137 MHz, AM), then Weather, then Marine, and finally Public Safety.',
			'For each, write down one frequency you heard and which ITU band it is in (VHF or UHF).',
			'Try a Limit Search from 462.5500 to 462.7250 MHz to find GMRS repeater outputs near you.',
			'Compare your list with the spectrum map above.'
		],
		safety: [rules.receiveOnly, rules.florida]
	},
	{
		id: 'sdr-band-tour',
		device: 'RTL-SDR',
		title: 'See a whole band at once',
		goal: 'Watch FM broadcast stations side by side on the waterfall, which no scanner can show.',
		steps: [
			'Choose the FM broadcast preset and press Start (use the demo band if your dongle is not connected).',
			'Each bright stripe is a station about 200 kHz wide. Hover to read its frequency.',
			'Retune to NOAA weather: the stations there are only about 10–15 kHz wide. Compare the widths.'
		],
		safety: [rules.receiveOnly],
		sdr: { preset: 97_900_000 }
	},
	{
		id: 'uv9g-power-steps',
		device: 'UV-9G',
		transmits: true,
		title: 'Hear 10 dB with your own ears',
		goal: 'Transmit on low and then high power and see how much difference 10 dB makes on a receiver across the house.',
		steps: [
			'Program GMRS channel 15 (462.5500 MHz) on the UV-9G and the same frequency on the WS1040 (or tune the RTL-SDR to it). Put the receiver in another room.',
			'Listen first. If the channel is quiet, transmit for two seconds on Low (0.5 W) and say your call sign. Note the scanner\'s signal bars (or the dBFS reading in Spectrum Lab).',
			'Do the same on High (5 W): ten times the power, 10 dB more. Note the new reading.',
			'Ten times the power is a clear step up on the meter, but far less than "ten times the range": range grows only about 3.2 times for 10 dB in free space.'
		],
		safety: [rules.gmrsShort, rules.gmrsId, rules.overload, rules.antenna, rules.exposure]
	},
	{
		id: 'uv9g-gmrs-plan',
		device: 'UV-9G',
		title: 'Check your channels against the rules',
		goal: 'Open your channel list in the UV-9G Programmer and confirm each GMRS channel is within Part 95E.',
		steps: [
			'Read the radio in UV-9G Programmer (or open your saved image).',
			'Check that channels 8–14 are Narrow and Low, as the explorer above shows (0.5 W ERP, 12.5 kHz).',
			'Check that repeater channels 15R–22R transmit 5 MHz above where they receive.',
			'Make sure nothing outside GMRS can transmit: set non-GMRS channels (weather, ham, marine) to TX off.'
		],
		safety: ['Weather, marine, and ham frequencies are receive only for you. TX off makes the radio refuse to transmit there by mistake.']
	},
	{
		id: 'ws1040-am-vs-fm',
		device: 'WS1040',
		title: 'AM and FM by ear',
		goal: 'Hear how AM and FM sound different on real signals.',
		steps: [
			'Search the aircraft band (118–137 MHz). Aircraft use AM: listen for the hiss under weak signals, and for two pilots heard at once (a squeal, called a heterodyne).',
			'Switch to a NOAA weather channel (FM). Notice the quiet background once the signal is strong: FM\'s capture effect hides noise.',
			'On a weak NOAA station, hear FM break up into bursts of noise instead of fading smoothly like AM.'
		],
		safety: [rules.receiveOnly]
	},
	{
		id: 'sdr-see-modulation',
		device: 'RTL-SDR',
		title: 'See AM sidebands and FM swing',
		goal: 'Watch the shapes of AM and FM signals in the waterfall.',
		steps: [
			'Choose the Aircraft preset. An AM signal shows a steady carrier line with sidebands that flicker either side while someone talks.',
			'Choose NOAA weather. FM has no fixed carrier: the trace wiggles left and right with the voice.',
			'Choose FM broadcast: the same idea, but the swing is ±75 kHz instead of about ±5 kHz.'
		],
		safety: [rules.receiveOnly],
		sdr: { preset: 124_350_000 }
	},
	{
		id: 'ws1040-polarization',
		device: 'WS1040',
		title: 'Turn the antenna sideways',
		goal: 'Measure what cross-polarization costs on a vertical signal.',
		steps: [
			'Tune a weak NOAA station so the signal bars are not full.',
			'Hold the scanner so its antenna points straight up and note the bars. Then lay it on its side, antenna horizontal.',
			'Vertical stations into a horizontal antenna typically lose 10–20 dB. Write what you saw.'
		],
		safety: [rules.receiveOnly]
	},
	{
		id: 'ws1040-ground-plane',
		device: 'WS1040',
		title: 'Build a quarter-wave ground plane for weather radio',
		goal: 'Build a simple outdoor antenna for 162.5 MHz from wire and a BNC connector, and compare it with the stock antenna.',
		steps: [
			'Use the calculator above for 162.475 MHz: the quarter-wave element is about 44 cm (with the 0.95 factor).',
			'Solder a 44 cm stiff wire to the centre pin of a chassis-mount connector and four 44–46 cm radials to its body, bent down at about 45°. Feed it with 50 Ω coax to the WS1040\'s BNC jack.',
			'Mount it outside, as high as you safely can and well away from power lines.',
			'Compare the signal bars on your weakest NOAA station with the stock antenna and with this one.'
		],
		safety: [rules.receiveOnly, 'Stay well away from power lines, and do not leave an outdoor antenna connected in a thunderstorm.']
	},
	{
		id: 'uv9g-antenna-hold',
		device: 'UV-9G',
		title: 'Your body is part of the antenna',
		goal: 'Hear how a handheld\'s short antenna depends on your hand and body.',
		steps: [
			'Tune the UV-9G to a weak NOAA weather channel (receive only).',
			'Listen while you hold it normally, then set it on a wooden table, then hold it touching a metal railing or a car\'s roof.',
			'A handheld\'s "ground" half is the radio and your hand. Note which position gave the strongest, cleanest audio.'
		],
		safety: [rules.receiveOnly]
	},
	{
		id: 'uv9g-range-test',
		device: 'UV-9G',
		transmits: true,
		title: 'Simplex range test',
		goal: 'Find how far two handhelds reach on GMRS simplex in your neighbourhood, and compare it with the horizon calculator.',
		steps: [
			'You need a second GMRS radio held by someone your licence covers (your licence covers immediate family members) or another GMRS licensee.',
			'Pick an unused main channel, such as 16 (462.5750 MHz), on High power.',
			'One person stays put; the other walks or drives away, checking in every few hundred metres ("radio check, [call sign]").',
			'Write in your notebook the distance where the signal became scratchy and where it was lost. Compare with the line-of-sight figure for two 1.5 m antennas (about 10 km) and see how much buildings and trees cut it.'
		],
		safety: [rules.gmrsShort, rules.gmrsId, rules.antenna, rules.exposure, 'Do not talk on the radio while driving; let a passenger do it.']
	},
	{
		id: 'ws1040-noaa-dx',
		device: 'WS1040',
		title: 'How many weather stations can you hear?',
		goal: 'Discover how height and antenna change which distant NOAA transmitters you reach.',
		steps: [
			'Scan all seven NOAA channels (162.400 to 162.550 MHz) indoors and write down which ones you hear and their station IDs (each announces its call sign and location).',
			'Repeat outdoors, then from higher ground or with your ground-plane antenna.',
			'Each NOAA transmitter you hear farther away is evidence of line of sight to a tall tower. Look up each station\'s location on NOAA\'s Weather Radio station list.'
		],
		safety: [rules.receiveOnly]
	},
	{
		id: 'uv9g-repeater',
		device: 'UV-9G',
		transmits: true,
		title: 'Use a GMRS repeater (with permission)',
		goal: 'Program a local GMRS repeater with its input offset and tone, and talk through it.',
		steps: [
			'Find a GMRS repeater near Port St. Lucie in a repeater directory such as myGMRS.com, and read its access rules.',
			'Most repeaters are private. Ask the owner for permission first; many give the tone only after you ask.',
			'In the UV-9G Programmer, use the matching 15R–22R channel (+5 MHz) and set the TX tone the owner gives you.',
			'Listen first, then key up briefly with your call sign. Hear the repeater\'s "tail" after you let go.'
		],
		safety: ['Use a repeater only with its owner\'s permission.', rules.gmrsShort, rules.gmrsId, rules.exposure]
	},
	{
		id: 'ws1040-gmrs-listen',
		device: 'WS1040',
		title: 'Find GMRS repeaters by listening',
		goal: 'Use the scanner to find active repeater outputs and their tones.',
		steps: [
			'Limit Search from 462.5500 to 462.7250 MHz (the repeater outputs).',
			'When you hear one, note the frequency. If your scanner shows the received CTCSS or DCS tone (tone search), note it too.',
			'Watch for the same conversation on 467.xxx MHz, 5 MHz up: that is the user\'s input, heard directly only when they are close.'
		],
		safety: [rules.receiveOnly]
	},
	{
		id: 'ws1040-attenuator',
		device: 'WS1040',
		title: 'Tame an overloaded receiver',
		goal: 'See how a strong nearby signal swamps a receiver, and how the attenuator fixes it.',
		steps: [
			'Near a strong transmitter (a pager tower, or a family member keying a GMRS radio on low a metre away), scan nearby frequencies and listen for the same signal appearing where it should not.',
			'Turn on the WS1040\'s Attenuator for that channel (the WS1040 Programmer has an Attenuator column).',
			'The false signals disappear because the receiver\'s mixer is no longer overdriven, even though the real one gets 20 dB quieter.'
		],
		safety: [rules.receiveOnly, rules.overload]
	},
	{
		id: 'ws1040-harmonic',
		device: 'WS1040',
		transmits: true,
		title: 'Look for your own second harmonic',
		goal: 'Check how well the UV-9G\'s output filter removes harmonics.',
		steps: [
			'Put the WS1040 on 925.125 MHz (twice 462.5625 MHz) in the next room.',
			'On the UV-9G, choose GMRS channel 1, Low power. Listen first, then key for two seconds with your call sign.',
			'If you hear anything on 925.125 MHz, it is the radio\'s second harmonic, tens of dB below the main signal. A strong one would mean the radio\'s filter is not doing its job.'
		],
		safety: [rules.gmrsShort, rules.gmrsId, rules.overload, rules.antenna]
	},
	{
		id: 'sdr-gmrs-keyup',
		device: 'RTL-SDR',
		transmits: true,
		title: 'Watch your own signal appear',
		goal: 'Key up the UV-9G on GMRS and watch the signal, its FM swing and any splatter in the waterfall.',
		steps: [
			'Choose the GMRS preset and Start. In the demo band, use "Simulate my key-up" to see what to expect.',
			'With a real dongle: put the UV-9G on channel 1 (462.5625 MHz), Low power, at least two or three metres from the dongle.',
			'Listen first, then key for a few seconds and say your call sign. Watch the bright line appear, wiggle as you talk, and stop.',
			'Note the level above the noise floor in Spectrum Lab, then step back further and try again.'
		],
		safety: [rules.overload, rules.gmrsShort, rules.gmrsId, rules.antenna],
		sdr: { preset: 462_637_500, keyup: true }
	},
	{
		id: 'ws1040-p25',
		device: 'WS1040',
		title: 'Hear digital voice and a control channel',
		goal: 'Compare a P25 control channel\'s sound with decoded P25 voice.',
		steps: [
			'Load the St. Lucie County channels and talkgroups the earlier scanner task made, with the WS1040 Programmer.',
			'Program the system\'s control channel frequency as a plain conventional FM channel and listen: the steady buzzing is data at 4800 symbols per second.',
			'Now let the scanner track the system as trunked. It decodes the control channel silently and plays the voice.'
		],
		safety: [rules.receiveOnly, rules.noDecrypt, rules.florida]
	},
	{
		id: 'sdr-control-channel',
		device: 'RTL-SDR',
		title: 'See a control channel that never stops',
		goal: 'Spot a trunked system\'s control channel and the voice channels it hands out.',
		steps: [
			'Choose the 800 MHz P25 preset. The control channel is a steady stripe that never turns off.',
			'Short stripes that come and go nearby are voice channels being assigned.',
			'With SDRTrunk on your computer (a separate free program), the same dongle can follow the system and show talkgroup IDs.'
		],
		safety: [rules.receiveOnly, rules.noDecrypt],
		sdr: { preset: 851_212_500 }
	},
	{
		id: 'ws1040-trunk-follow',
		device: 'WS1040',
		title: 'Follow a talkgroup',
		goal: 'Watch the scanner follow talkgroups across voice channels.',
		steps: [
			'Scan the county system with only one talkgroup (for example a fire dispatch talkgroup) enabled.',
			'Each time it plays, look at the display: the talkgroup stays the same but the frequency shown changes. That is the controller handing out channels.',
			'Write down three frequencies you saw it use.'
		],
		safety: [rules.receiveOnly, rules.noDecrypt, rules.florida]
	},
	{
		id: 'computer-wifi-scan',
		device: 'Computer',
		title: 'Survey the Wi-Fi around you',
		goal: 'See which channels nearby networks use and how strong they are, from your Guix laptop.',
		steps: [
			'Run: nmcli -f SSID,CHAN,FREQ,RATE,SIGNAL,SECURITY dev wifi list (or, on a system without NetworkManager, sudo iw dev wlan0 scan | grep -E "freq|signal|SSID", using your Wi-Fi device name).',
			'Note how many networks are on 2.4 GHz channels 1, 6 and 11, and how many are on 5 or 6 GHz.',
			'Walk to another room and run it again. Signal is in dBm (iw) or percent (nmcli); write down how much your own network dropped through each wall.'
		],
		safety: ['Only scan and look. Do not try to join networks that are not yours.']
	},
	{
		id: 'computer-ble-scan',
		device: 'Computer',
		title: 'Watch Bluetooth devices advertise',
		goal: 'See BLE advertisements and use their signal strength to estimate distance.',
		steps: [
			'Run bluetoothctl, then type: scan on. Devices appear with their addresses and, when they change, an RSSI in dBm.',
			'Put your phone 1 m from the laptop and note its RSSI. Move it to 2 m and 4 m. In free space each doubling costs about 6 dB.',
			'Type scan off and quit when done.'
		],
		safety: ['Only look. Do not pair with devices that are not yours.']
	},
	{
		id: 'ws1040-iss',
		device: 'WS1040',
		title: 'Listen to the International Space Station',
		goal: 'Hear the ISS on 145.800 MHz FM and notice the Doppler shift.',
		steps: [
			'Look up the next visible ISS passes for Port St. Lucie (NASA\'s Spot the Station or any satellite pass app).',
			'Program 145.800 MHz, FM, on the WS1040 and go outside with a clear view of the sky.',
			'Activity is not constant: you may hear astronauts talking with schools (ARISS) or picture tones (SSTV). Notice the signal is strongest overhead.',
			'At the start of a pass the signal is about 3.5 kHz high; by the end, about 3.5 kHz low.'
		],
		safety: [rules.receiveOnly]
	},
	{
		id: 'sdr-adsb',
		device: 'RTL-SDR',
		title: 'See aircraft beacons at 1090 MHz',
		goal: 'Spot ADS-B bursts from planes overhead.',
		steps: [
			'Choose the ADS-B preset and Start. ADS-B messages are very short bursts: look for faint speckles across the band.',
			'A dedicated decoder (dump1090, a separate program) turns them into planes on a map. A scanner cannot decode them.',
			'Compare: the WS1040 can tune 1090 MHz but hears only clicks.'
		],
		safety: [rules.receiveOnly],
		sdr: { preset: 1_090_000_000 }
	},
	{
		id: 'ws1040-sweeper',
		device: 'WS1040',
		title: 'Find strong signals with the Spectrum Sweeper',
		goal: 'Use the scanner\'s Spectrum Sweeper to find nearby transmitters, a real-world use of quickly checking power across many frequencies.',
		steps: [
			'Start the WS1040\'s Spectrum Sweeper on all bands. It jumps to any strong nearby signal.',
			'Have a family member key a GMRS radio on Low for a moment (with your call sign) and see the sweeper catch it.',
			'Compare with the RTL-SDR: the sweeper checks one frequency at a time very fast, while the SDR sees a 2 MHz slice all at once.'
		],
		safety: [rules.receiveOnly, rules.gmrsId]
	},
	{
		id: 'sdr-iq-centre',
		device: 'RTL-SDR',
		title: 'Find the centre spike',
		goal: 'See the DC spike that a zero-IF receiver shows at its centre frequency.',
		steps: [
			'Start your RTL-SDR on any quiet frequency and look at the exact middle of the display.',
			'A small spike that moves with you when you retune is not a station: it is the dongle\'s own DC offset in I and Q.',
			'Retune so a real signal sits just off-centre: it stays at its own frequency while the spike follows the centre.'
		],
		safety: [rules.receiveOnly],
		sdr: { preset: 162_475_000 }
	},
	{
		id: 'uv9g-predict-range',
		device: 'UV-9G',
		title: 'Predict, then compare',
		goal: 'Use the link budget to predict your simplex range, then compare it with your range test.',
		steps: [
			'Set the link budget above to 5 W, 462.6 MHz, 0 dBi antennas, 16 kHz, a 7 dB noise figure and 12 dB SNR.',
			'Adjust "extra losses" until the predicted range matches what you measured in the Simplex range test (see your notebook).',
			'That extra loss is your neighbourhood\'s clutter. Use it to predict what Low (0.5 W) would reach, and test it next time.'
		]
	}
];

/**
 * Return experiments by id, in the order given, skipping unknown ids.
 * @param {string[]} ids experiment ids
 */
export const experimentsById = (ids) => ids.map((id) => experiments.find((e) => e.id === id)).filter((e) => e !== undefined);
