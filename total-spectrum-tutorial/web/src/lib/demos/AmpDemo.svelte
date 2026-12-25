<!-- Lesson "amplifiers": gain, clipping and the harmonics clipping makes. -->
<script>
	import { clippedSine, sample, magnitudes, toDb } from '#lib/rf.js';
	import Plot from './Plot.svelte';

	let gain = $state(0.8);
	const limit = 1;
	const n = 128;
	let out = $derived(sample((t) => clippedSine(t * 4, gain, limit), n, 1 - 1 / n));
	let harm = $derived(magnitudes(out));
	// The tone completes 4 cycles in the window, so harmonic h is bin 4h.
	let levels = $derived([1, 2, 3, 4, 5, 6, 7].map((h) => harm[4 * h]));
	let worst = $derived(Math.max(...levels.slice(1)));
	let rel = $derived(worst > 1e-9 ? toDb((worst / levels[0]) ** 2) : -Infinity);
</script>

<div class="demo">
	<h3>Overdrive an amplifier</h3>
	<div class="controls">
		<label>Gain: {gain.toFixed(2)}× (the output can swing at most ±1)
			<input type="range" min="0.2" max="4" step="0.05" bind:value={gain} /></label>
	</div>
	<Plot series={[{ values: out, cls: 'w1', label: 'amplifier output' }]} height={110} min={-1.2} max={1.2} caption="Output waveform" />
	<svg class="plot" viewBox="0 0 600 110" role="img" aria-label="Harmonics of the output" style="margin-top:0.5rem">
		{#each levels as m, i (i)}
			<rect class={i ? 'bar2' : 'bar'} x={20 + i * 80} y={92 - Math.min(1, m / 1.3) * 80} width="40" height={Math.min(1, m / 1.3) * 80} />
			<text x={24 + i * 80} y="106">{i === 0 ? 'f' : `${i + 1}f`}</text>
		{/each}
	</svg>
	<div class="readout">
		<div><b>{gain <= limit ? 'Clean' : 'Clipping'}</b><span>{gain <= limit ? 'a pure sine has only the fundamental' : 'flattened tops add harmonics'}</span></div>
		<div><b>{Number.isFinite(rel) ? `${rel.toFixed(0)} dB` : 'none'}</b><span>strongest harmonic, relative to the wanted signal</span></div>
	</div>
	<p class="small muted">A transmitter's output filter removes harmonics; the FCC limits how strong any that are left may be. Symmetric clipping makes odd harmonics (3f, 5f…).</p>
</div>
