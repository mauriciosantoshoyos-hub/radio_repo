<script>
	import FourierDemo from '#lib/demos/FourierDemo.svelte';
</script>

<p>Joseph Fourier showed in 1807 that any repeating signal, however jagged, is a sum of sine waves at whole-number multiples of its basic frequency. Every non-repeating signal is a sum of sines too, over a continuous range of frequencies. That idea is the bridge between the two ways of seeing a signal: in <b>time</b> (an oscilloscope trace) and in <b>frequency</b> (a spectrum, like the Spectrum Lab).</p>

<h2>Building a square wave</h2>
<p>A square wave is the sum of a sine at its frequency f, plus one at 3f with a third of the size, one at 5f with a fifth, and so on. With only a few terms the corners are rounded; perfect corners need infinitely many. Try it:</p>
<FourierDemo />

<h2>What it means for radio</h2>
<ul>
	<li><b>Bandwidth follows sharpness.</b> A signal that changes abruptly contains high frequencies. Keying a carrier on and off instantly, or clipping it, spreads energy far beyond the channel: splatter and "key clicks". Transmitters shape every edge to keep their spectrum tidy.</li>
	<li><b>Modulation is just this.</b> The sidebands in the AM/FM lesson are the frequencies Fourier says the modulated wave contains.</li>
	<li><b>Filters act on frequencies.</b> A low-pass filter keeps the low terms of the sum and drops the high ones, which is how a transmitter's filter turns its clipped output back into a clean sine.</li>
</ul>

<h2>The FFT</h2>
<p>Computers use the <b>discrete Fourier transform</b> on blocks of samples, almost always through the <b>fast Fourier transform (FFT)</b>, which needs about N log N steps instead of N². The Spectrum Lab takes 1024 I/Q samples, applies a tapering <b>window</b> (Hann) so a strong signal doesn't smear, runs an FFT, and averages four of them for each line. The <b>resolution</b> is the sample rate divided by the FFT size: 2.048 MS/s ÷ 1024 = 2 kHz per bin. A narrow FM signal covers several bins; a single tone sits in one.</p>
<p>Your WS1040's Spectrum Sweeper and the SDR answer the same question, where is the energy, in opposite ways: the scanner checks one frequency at a time very quickly, while the FFT measures a whole slice from one block of samples.</p>
