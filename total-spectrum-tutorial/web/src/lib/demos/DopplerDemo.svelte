<!-- Lesson "cellular": the Doppler shift of the ISS's 145.800 MHz downlink during a pass. -->
<script>
	import { dopplerHz, sample } from '#lib/rf.js';
	import Plot from './Plot.svelte';

	let elevation = $state(60);
	// A simple pass model: the closing speed swings from +v to -v, more
	// sharply for a high pass. ISS orbital speed is about 7.66 km/s.
	const v = 7660;
	let sharp = $derived(1 + (elevation / 90) * 6);
	let shift = $derived(sample((t) => dopplerHz(145.8e6, v * 0.95 * -Math.tanh(sharp * (t - 0.5) * 2)), 200, 1));
</script>

<div class="demo">
	<h3>Doppler shift on an ISS pass</h3>
	<div class="controls">
		<label>Highest elevation of the pass: {elevation}° <input type="range" min="5" max="90" step="5" bind:value={elevation} /></label>
	</div>
	<Plot series={[{ values: shift, cls: 'w1', label: 'frequency offset' }]} height={130} min={-4000} max={4000} caption="Offset from 145.800 MHz over about 10 minutes: +3.5 kHz rising, −3.5 kHz setting" />
	<div class="readout">
		<div><b>±{(dopplerHz(145.8e6, v * 0.95) / 1000).toFixed(1)} kHz</b><span>largest shift at 145.8 MHz</span></div>
		<div><b>±{(dopplerHz(437.8e6, v * 0.95) / 1000).toFixed(1)} kHz</b><span>at 437.8 MHz: three times more</span></div>
	</div>
	<p class="small muted">A simplified pass model. Narrow FM voice is about ±5 kHz wide, so at 145.8 MHz the shift is tolerable; at UHF you would retune during the pass.</p>
</div>
