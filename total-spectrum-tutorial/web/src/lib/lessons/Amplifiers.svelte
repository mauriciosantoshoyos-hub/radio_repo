<script>
	import AmpDemo from '#lib/demos/AmpDemo.svelte';
</script>

<p>An <b>amplifier</b> uses a small signal to control a larger flow of power from a battery or supply. A transistor works like a valve: a small change at its input makes a large change in the current through it.</p>

<h2>Gain and efficiency</h2>
<p><b>Gain</b> is output over input, usually in dB. A receiver's chain may add 100 dB or more. A transmitter's final amplifier takes a few milliwatts from the oscillator up to watts. Not all supply power becomes radio: <b>efficiency</b> is RF out over DC in. The rest becomes heat, which is why a handheld warms up on a long transmission and why the UV-9G has a transmit time-out.</p>

<h2>Classes</h2>
<ul>
	<li><b>Class A:</b> always conducting, very linear, wasteful (under 50% efficient). Used in small receive stages.</li>
	<li><b>Class B and AB:</b> two halves share the work. More efficient, still fairly linear. Used in SSB and digital transmitters.</li>
	<li><b>Class C:</b> conducts only in short pulses, 70% efficient or more, but badly distorts the waveform. Fine for FM, whose information isn't in the amplitude; a tuned circuit after it restores a clean sine.</li>
	<li><b>Switching classes (D, E):</b> transistors fully on or off, very efficient, used where filtering can clean up the result.</li>
</ul>

<h2>Distortion and harmonics</h2>
<p>Drive an amplifier past what its supply allows and the tops of the wave flatten: <b>clipping</b>. A flattened sine is a sine plus <b>harmonics</b> at 2, 3, 4… times the frequency. A transmitter at 462.5625 MHz could then also transmit at 925.125 and 1387.69 MHz, interfering with other services. Every transmitter ends with a <b>low-pass filter</b> to remove them, and the FCC limits what may remain.</p>

<AmpDemo />

<p>Linear amplifiers matter for signals whose amplitude carries information: AM, SSB, and modern digital ones like Wi-Fi's QAM and OFDM. Push those into clipping and you get splatter into neighbouring channels and garbled data, which is why Wi-Fi radios turn down their power when they use their densest constellations.</p>
