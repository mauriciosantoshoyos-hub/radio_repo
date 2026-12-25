<!-- Lesson "spectrum": the radio spectrum on a log scale, with services and
     which of M's receivers can hear each one. -->
<script>
	import { ituBands, emRegions, services, devices } from '#lib/bands.js';
	import { logX } from '#lib/plot.js';
	import { formatHz, wavelength, formatLength } from '#lib/rf.js';

	let view = $state('radio');
	let picked = $state(services.find((s) => s.name === 'NOAA Weather Radio'));
	let show = $state({ ws1040: true, uv9g: true, sdr: true });
	const W = 720;
	let lo = $derived(view === 'radio' ? 3e3 : 3e3);
	let hi = $derived(view === 'radio' ? 300e9 : 3e21);
	const x = (/** @type {number} */ f) => logX(f, lo, hi, W);
	const deviceRows = /** @type {const} */ (['ws1040', 'uv9g', 'sdr']);
</script>

<div class="demo">
	<h3>The spectrum map</h3>
	<div class="chips">
		<button aria-pressed={view === 'radio'} onclick={() => (view = 'radio')}>Radio (3 kHz – 300 GHz)</button>
		<button aria-pressed={view === 'em'} onclick={() => (view = 'em')}>Whole electromagnetic spectrum</button>
	</div>
	<svg class="plot" viewBox="0 0 {W} {view === 'radio' ? 230 : 90}" role="img" aria-label="Spectrum chart">
		{#if view === 'radio'}
			{#each ituBands as b (b.name)}
				<rect x={x(b.lo)} y="0" width={x(b.hi) - x(b.lo)} height="22" fill="var(--panel)" stroke="var(--line)" />
				<text x={x(b.lo) + 4} y="15" class="label">{b.name}</text>
			{/each}
			{#each services as s, i (s.name)}
				<g role="button" tabindex="0" style="cursor:pointer" onclick={() => (picked = s)} onkeydown={(e) => e.key === 'Enter' && (picked = s)}>
					<rect x={x(s.lo) - 1.5} y={30 + (i % 6) * 14} width={Math.max(3, x(s.hi) - x(s.lo))} height="10" rx="2"
						fill={picked === s ? 'var(--wave-2)' : 'var(--wave)'} />
				</g>
			{/each}
			{#each deviceRows as d, i (d)}
				{#if show[d]}
					{#each devices[d].ranges as [a, b] (a)}
						<rect x={x(a)} y={128 + i * 18} width={Math.max(2, x(b) - x(a))} height="12" fill="var(--wave-3)" opacity="0.8" />
					{/each}
					<text x={x(devices[d].ranges.at(-1)[1]) + 6} y={138 + i * 18}>{devices[d].name}</text>
				{/if}
			{/each}
			{#each [1e3 * 10, 1e6, 1e9, 1e11] as f (f)}
				<line class="axis" x1={x(f)} x2={x(f)} y1="185" y2="195" />
				<text x={x(f) + 2} y="208">{formatHz(f)}</text>
			{/each}
			<text x="4" y="225">Wavelength: {formatLength(wavelength(lo))} at the left, {formatLength(wavelength(hi))} at the right</text>
		{:else}
			{#each emRegions as r, i (r.name)}
				<rect x={x(r.lo)} y="10" width={x(r.hi) - x(r.lo)} height="34" fill={i === 2 ? 'var(--wave-2)' : i % 2 ? 'var(--panel)' : 'var(--wave)'} opacity="0.8" stroke="var(--line)" />
				<text x={x(r.lo) + 4} y={60 + (i % 2) * 14} class="label">{r.name}</text>
			{/each}
		{/if}
	</svg>
	{#if view === 'radio'}
		<div class="chips" style="margin-top:0.5rem">
			{#each deviceRows as d (d)}
				<button aria-pressed={show[d]} onclick={() => (show[d] = !show[d])}>{devices[d].name}</button>
			{/each}
		</div>
		{#if picked}
			<div class="callout">
				<p><b>{picked.name}</b>: {formatHz(picked.lo)}{picked.hi !== picked.lo ? ` to ${formatHz(picked.hi)}` : ''}
					(wavelength about {formatLength(wavelength(picked.lo))})</p>
				<p>{picked.note}</p>
				<p class="small muted">You can listen with: {picked.listen.length ? picked.listen.map((d) => devices[d].name).join(', ') : 'none of your three receivers'}.</p>
			</div>
		{/if}
		<p class="small muted">Click a blue bar to read about that service. Purple bars show what each of your receivers can tune.</p>
	{:else}
		<p class="small muted">Radio is only the low-frequency end. Light is the same kind of wave about a million times higher in frequency than Wi-Fi.</p>
	{/if}
</div>
