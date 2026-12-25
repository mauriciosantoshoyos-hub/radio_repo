<!-- Lesson "waves": a travelling wave whose wavelength follows the frequency. -->
<script>
	import { wavelength, formatHz, formatLength } from '#lib/rf.js';
	import { linePath } from '#lib/plot.js';

	const presets = [
		['AM radio', 1e6],
		['FM radio', 98e6],
		['NOAA weather', 162.55e6],
		['GMRS', 462.5625e6],
		['Wi-Fi 2.4 GHz', 2.437e9],
		['Wi-Fi 6 GHz', 6.105e9]
	];
	let exp = $state(Math.log10(162.55e6));
	let running = $state(true);
	let phase = $state(0);
	let hz = $derived(10 ** exp);
	let lambda = $derived(wavelength(hz));
	// The box shows 3 m of space, so wavelengths from about 1 cm to 3 m are visible.
	const spanMetres = 3;
	let points = $derived(
		Array.from({ length: 600 }, (_, i) => Math.sin(2 * Math.PI * ((i / 600) * spanMetres) / lambda - phase))
	);
	let compare = $derived(
		lambda > 100 ? 'longer than a football field' : lambda > 10 ? 'about a house or a bus' : lambda > 1 ? 'about a person or a door'
			: lambda > 0.3 ? 'about a forearm' : lambda > 0.05 ? 'about a phone' : 'about a fingernail or less'
	);

	$effect(() => {
		if (!running) return;
		let id = requestAnimationFrame(function step() {
			phase = (phase + 0.08) % (2 * Math.PI);
			id = requestAnimationFrame(step);
		});
		return () => cancelAnimationFrame(id);
	});
</script>

<div class="demo">
	<h3>Frequency and wavelength</h3>
	<div class="chips">
		{#each presets as [name, f] (name)}
			<button aria-pressed={Math.abs(hz - f) / f < 0.001} onclick={() => (exp = Math.log10(f))}>{name}</button>
		{/each}
	</div>
	<div class="controls">
		<label>Frequency: {formatHz(hz)}
			<input type="range" min="5" max="10.5" step="0.005" bind:value={exp} />
		</label>
		<label class="inline"><input type="checkbox" bind:checked={running} /> Animate</label>
	</div>
	<svg class="plot" viewBox="0 0 600 120" role="img" aria-label="Wave across 3 metres">
		<line class="axis" x1="0" x2="600" y1="60" y2="60" />
		<path class="w1" d={linePath(points, 600, 100, -1, 1)} transform="translate(0 10)" />
		{#each [0, 1, 2, 3] as m (m)}
			<line class="axis" x1={m * 200} x2={m * 200} y1="110" y2="120" />
			<text x={m * 200 + 3} y="118">{m} m</text>
		{/each}
	</svg>
	<div class="readout">
		<div><b>{formatLength(lambda)}</b><span>wavelength (λ = c ÷ f)</span></div>
		<div><b>{(hz / 1e6).toLocaleString(undefined, { maximumFractionDigits: 4 })} million</b><span>cycles every second</span></div>
		<div><b>{compare}</b><span>one wavelength is</span></div>
	</div>
	{#if lambda > spanMetres}<p class="small muted">The wave is longer than the 3 m box, so you only see part of one cycle.</p>{/if}
	{#if lambda < 0.02}<p class="small muted">The waves are so short they blur together at this scale.</p>{/if}
</div>
