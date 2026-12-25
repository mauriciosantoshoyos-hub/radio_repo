<script>
	import ConstellationDemo from '#lib/demos/ConstellationDemo.svelte';
</script>

<p>Digital radio still changes a carrier's amplitude, frequency or phase, but in fixed steps that stand for bits. Each step held for a moment is a <b>symbol</b>.</p>

<h2>The basic keys</h2>
<ul>
	<li><b>ASK / OOK</b> (amplitude-shift keying, on-off keying): carrier on for 1, off for 0. Garage remotes and Morse code.</li>
	<li><b>FSK</b> (frequency-shift keying): one frequency for 0, another for 1. With four frequencies, each symbol carries 2 bits. P25 Phase I uses four-level FSK called <b>C4FM</b> at 4800 symbols per second: 9600 bits per second in a 12.5 kHz channel. Bluetooth uses a smoothed form, GFSK.</li>
	<li><b>PSK</b> (phase-shift keying): the carrier's timing (phase) jumps between set positions. QPSK uses four phases for 2 bits per symbol.</li>
	<li><b>QAM</b> (quadrature amplitude modulation): change phase and amplitude together, giving a grid of points. 16-QAM carries 4 bits, 256-QAM 8, 1024-QAM (Wi-Fi 6) 10, and 4096-QAM (Wi-Fi 7) 12.</li>
</ul>

<h2>Constellations</h2>
<p>Plot each symbol by its amplitude and phase and you get a <b>constellation</b>. The receiver decides which point each received symbol is nearest to. Noise blurs every point into a cloud; when the clouds of neighbouring points overlap, symbols are misread.</p>

<ConstellationDemo />

<p>That is the central trade-off of digital radio: more points mean more bits per symbol, but each point is closer to its neighbours, so it takes a cleaner signal (a higher <b>SNR</b>). Wi-Fi and phones measure the link many times a second and pick the densest constellation that still works. Walk away from the router and your speed drops in steps as it falls back.</p>

<h2>Error correction and vocoders</h2>
<p>Real systems add extra bits so the receiver can find and fix errors (<b>forward error correction</b>). Digital voice systems like P25 also compress speech with a <b>vocoder</b>, which is why P25 sounds slightly robotic and why, when the signal gets too weak, it goes silent or warbles rather than getting gradually noisier as FM does.</p>
