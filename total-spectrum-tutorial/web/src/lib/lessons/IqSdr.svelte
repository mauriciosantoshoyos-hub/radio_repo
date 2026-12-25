<script>
	import IQDemo from '#lib/demos/IQDemo.svelte';
</script>

<p>An SDR's hardware does as little as possible: tune, filter, and convert to numbers. Everything else, from demodulating FM to decoding P25, is software. Those numbers come in pairs called <b>I and Q</b>.</p>

<h2>Why two numbers?</h2>
<p>The tuner mixes the incoming band down so your chosen centre frequency becomes 0 Hz. A signal 100 kHz above the centre and one 100 kHz below then both become 100 kHz tones, and a single stream of samples can't tell which is which. So the receiver mixes twice, with two copies of the oscillator a quarter-cycle (90°) apart. <b>I</b> (in-phase) and <b>Q</b> (quadrature) together describe a rotating arrow, a <b>phasor</b>: it spins one way for signals above the centre and the other way for signals below.</p>
<IQDemo />
<p>Mathematically each sample is a complex number, I + jQ. Its length is the signal's amplitude and its angle is the phase, which is exactly what AM, FM, PSK and QAM change. FM demodulation becomes "how fast is the angle turning?"; AM becomes "how long is the arrow?".</p>

<h2>Sampling and Nyquist</h2>
<p>To capture a signal you must sample it at least twice per cycle of its highest frequency (the <b>Nyquist rate</b>). With complex I/Q samples, a rate of 2.4 million samples per second captures a 2.4 MHz-wide slice, centred on the tuned frequency. Anything outside that slice that the filter fails to remove folds back in as <b>aliases</b>.</p>

<h2>Inside an RTL-SDR</h2>
<p>A typical dongle pairs an R820T2 or R828D tuner (about 24–1766 MHz) with the RTL2832U chip, originally meant for DVB-T television. The tuner shifts the band to a low IF; the RTL2832U digitises it with an <b>8-bit</b> converter and delivers I/Q over USB. Eight bits give roughly 48 dB of dynamic range: a very strong signal nearby forces the gain down and hides weak ones, so gain control matters.</p>
<p><code>rtl_tcp</code>, from the rtl-sdr package, serves those samples over a network socket: on connect it sends a 12-byte header ("RTL0", the tuner type, the number of gain steps), then an endless stream of unsigned 8-bit I/Q pairs. The client sends 5-byte commands for frequency, sample rate and gain. The Spectrum Lab's Go server speaks exactly this, which you can read in <code>features/rtltcp.go</code>.</p>
<p>The bright spike exactly in the centre of many dongles' displays is not a station: it is a small DC offset in I and Q, which shows up at 0 Hz. The experiment shows how to tell.</p>
