<!-- Lesson "fourier": building a square wave out of sines. -->
<script>
	import { squareFromHarmonics, sample } from '#lib/rf.js';
	import Plot from './Plot.svelte';

	let n = $state(3);
	let wave = $derived(sample((t) => squareFromHarmonics(t * 2, n), 400, 1));
	let parts = $derived(
		Array.from({ length: Math.min(n, 4) }, (_, k) => ({
			values: sample((t) => ((4 / Math.PI) * Math.sin(2 * Math.PI * (2 * k + 1) * t * 2)) / (2 * k + 1), 400, 1),
			cls: 'w3',
			label: `harmonic ${2 * k + 1}`
		}))
	);
</script>

<div class="demo">
	<h3>Add harmonics, get a square wave</h3>
	<div class="controls">
		<label>Odd harmonics added: {n} <input type="range" min="1" max="40" step="1" bind:value={n} /></label>
	</div>
	<Plot series={[...parts, { values: wave, cls: 'w1', label: 'sum' }]} height={150} min={-1.6} max={1.6} caption="Thin lines: the first sines. Thick line: their sum." />
	<svg class="plot" viewBox="0 0 600 90" role="img" aria-label="Spectrum of the sum" style="margin-top:0.5rem">
		{#each Array.from({ length: 20 }, (_, k) => k) as k (k)}
			{#if k % 2 === 0 && k / 2 < n}<rect class="bar" x={10 + k * 29} y={78 - 70 / (k + 1)} width="16" height={70 / (k + 1)} />{/if}
		{/each}
		<text x="4" y="88">Spectrum: 1, 1/3, 1/5, 1/7… of the fundamental</text>
	</svg>
	<p class="small muted">Sharp edges need high frequencies. That is why a keyed or clipped signal splatters across neighbouring channels unless it is filtered.</p>
</div>
