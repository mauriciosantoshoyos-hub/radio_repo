<script>
	import LinkBudgetDemo from '#lib/demos/LinkBudgetDemo.svelte';
</script>

<p>Whether a link works comes down to one comparison: is the signal arriving at the receiver comfortably above what the receiver needs? The <b>link budget</b> accounts for every decibel in between.</p>

<h2>The noise floor</h2>
<p>Every warm object makes random electrical noise. At room temperature (290 K) the unavoidable <b>thermal noise</b> is −174 dBm in every hertz of bandwidth:</p>
<p class="formula">noise (dBm) = −174 + 10 log10(bandwidth in Hz)</p>
<p>A 12.5 kHz narrow FM receiver therefore starts at about −133 dBm of noise; a 20 MHz Wi-Fi channel at about −101 dBm. Wider channels collect more noise, which is part of why fast links need strong signals.</p>

<h2>Noise figure and sensitivity</h2>
<p>Real receivers add noise of their own: the <b>noise figure</b>, often 5–8 dB for a handheld, 1 dB for a good preamp. Each mode then needs a certain <b>SNR</b> to work: around 12 dB for intelligible narrow FM (the "12 dB SINAD" figure on radio specs), a few dB for robust data, 30 dB or more for Wi-Fi's densest QAM.</p>
<p class="formula">sensitivity = −174 + 10 log10(B) + noise figure + required SNR</p>

<h2>The budget</h2>
<p>Start with transmitter power in dBm, add the transmit antenna's gain, subtract the path loss and every other loss (cables, connectors, walls, foliage, your body), add the receive antenna's gain. Compare with sensitivity: the difference is the <b>margin</b>. Engineers plan 10–20 dB of margin for <b>fading</b>, the moment-to-moment ups and downs from multipath.</p>
<LinkBudgetDemo />

<h2>What to improve first</h2>
<ul>
	<li><b>Height and a clear path</b> often cut losses by 20 dB or more, worth more than any power increase.</li>
	<li><b>Antennas count twice:</b> gain at either end helps both directions of a two-way link.</li>
	<li><b>Narrower bandwidth</b> lowers noise: narrow FM gains about 2 dB of sensitivity over wide, at some cost in audio.</li>
	<li><b>Power</b> is the most expensive decibel: 5 W to 50 W is only 10 dB.</li>
</ul>
<p>Now measure what your own neighbourhood costs: the last experiment compares your prediction with the range test you did in lesson 7.</p>
