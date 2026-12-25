<!-- Lesson "modulation": a tone carried by AM or FM, in time and frequency. -->
<script>
	import { amSignal, fmSignal, sample, magnitudes, carsonHz } from '#lib/rf.js';
	import Plot from './Plot.svelte';

	let mode = $state('am');
	let depth = $state(0.6);
	let index = $state(2.5);
	// Scaled-down frequencies so a few cycles fit on screen: the carrier is
	// 20 times the tone, as if 20 kHz carried a 1 kHz whistle.
	const tone = 2;
	const carrier = 40;
	const n = 256;
	let message = $derived(sample((t) => Math.cos(2 * Math.PI * tone * t), n, 1 - 1 / n));
	let wave = $derived(
		sample((t) => (mode === 'am' ? amSignal(t, carrier, tone, depth) / (1 + depth) : fmSignal(t, carrier, tone, index)), n, 1 - 1 / n)
	);
	let spectrum = $derived(magnitudes(wave).slice(carrier - 16, carrier + 17));
	let widthKhz = $derived(mode === 'am' ? 2 * 3 : carsonHz(index * 3000, 3000) / 1000);
</script>

<div class="demo">
	<h3>AM and FM side by side</h3>
	<div class="chips">
		<button aria-pressed={mode === 'am'} onclick={() => (mode = 'am')}>AM: change the strength</button>
		<button aria-pressed={mode === 'fm'} onclick={() => (mode = 'fm')}>FM: change the frequency</button>
	</div>
	<div class="controls">
		{#if mode === 'am'}
			<label>Modulation depth: {Math.round(depth * 100)}% <input type="range" min="0" max="1.4" step="0.05" bind:value={depth} /></label>
		{:else}
			<label>Modulation index: {index} <input type="range" min="0" max="8" step="0.25" bind:value={index} /></label>
		{/if}
	</div>
	<Plot series={[{ values: message, cls: 'w2', label: 'the audio tone' }]} height={70} min={-1.1} max={1.1} caption="The message: an audio tone" />
	<div style="height:0.5rem"></div>
	<Plot series={[{ values: wave, cls: 'w1', label: 'the radio signal' }]} height={120} min={-1.1} max={1.1} caption="What the antenna sends" />
	<div style="height:0.5rem"></div>
	<svg class="plot" viewBox="0 0 660 110" role="img" aria-label="Spectrum of the signal">
		{#each spectrum as m, i (i)}
			<rect class={i === 16 ? 'bar2' : 'bar'} x={i * 20 + 4} y={95 - Math.min(1, m) * 85} width="12" height={Math.min(1, m) * 85} />
		{/each}
		<text x="4" y="107">Spectrum: the carrier (orange) and the sidebands the message adds</text>
	</svg>
	<div class="readout">
		<div><b>{widthKhz.toFixed(0)} kHz</b><span>bandwidth for 3 kHz voice{mode === 'fm' ? ` with ${(index * 3).toFixed(1)} kHz deviation (Carson's rule)` : ' (two sidebands)'}</span></div>
		{#if mode === 'am' && depth > 1}<div><b class="error">Overmodulated</b><span>the envelope folds over: distortion and splatter onto neighbours</span></div>{/if}
		{#if mode === 'fm' && index < 0.5}<div><b>Narrowband</b><span>almost no sidebands beyond the first pair</span></div>{/if}
	</div>
</div>
