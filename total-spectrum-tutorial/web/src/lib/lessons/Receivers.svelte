<script>
	import SuperhetDemo from '#lib/demos/SuperhetDemo.svelte';
</script>

<p>A receiver has three jobs: pick one signal out of thousands, make it strong enough to use, and turn it back into sound or data.</p>

<h2>The stages</h2>
<ol>
	<li><b>Front-end filter:</b> lets through only the band you are tuned to, so strong signals elsewhere don't get in.</li>
	<li><b>Low-noise amplifier (LNA):</b> boosts the faint antenna signal while adding as little noise of its own as possible.</li>
	<li><b>Mixer and local oscillator:</b> shift the signal to a fixed frequency (below).</li>
	<li><b>IF filter and amplifier:</b> a sharp filter keeps exactly one channel; amplifiers then add most of the gain.</li>
	<li><b>Demodulator:</b> recovers the audio from AM or FM, or the bits from a digital signal.</li>
	<li><b>Squelch and audio amplifier:</b> mute the noise, drive the speaker.</li>
</ol>

<h2>The superheterodyne idea</h2>
<p>Building a razor-sharp filter that tunes from 25 MHz to 1300 MHz is almost impossible. Edwin Armstrong's trick (1918) was to move the signal instead. A <b>mixer</b> multiplies the incoming signal with a <b>local oscillator</b>, producing their sum and difference. Tune the oscillator so the difference always lands on one fixed <b>intermediate frequency (IF)</b>, such as 10.7 MHz, and the excellent fixed filters can live there. Nearly every radio since, including your UV-9G and WS1040, works this way; many use two or three IFs in a row.</p>

<SuperhetDemo />

<h2>Images</h2>
<p>The catch: a second frequency, the <b>image</b>, on the other side of the oscillator, also mixes down to the IF. The front-end filter must block it. If a strong station sits at your image frequency, you hear it as if it were on your channel. A scanner that hears a "ghost" station where none should be is often showing you an image.</p>

<h2>Overload and intermodulation</h2>
<p>A very strong signal nearby, even off-channel, can push the LNA or mixer beyond its linear range. Then two strong signals mix with each other inside the receiver and produce false signals (<b>intermodulation</b>), or the strong one simply deafens it (<b>desensitisation</b>). The cure is less signal: an <b>attenuator</b>, a filter, or moving away. Scanners near pager or cell towers suffer this most.</p>
