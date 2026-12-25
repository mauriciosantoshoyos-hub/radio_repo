<!-- Lesson "propagation": the radio horizon and free-space loss. -->
<script>
	import { horizonKm, lineOfSightKm, fsplDb } from '#lib/rf.js';

	let h1 = $state(1.5);
	let h2 = $state(1.5);
	let km = $state(3);
	let mhz = $state(462.6);
	let los = $derived(lineOfSightKm(h1, h2));
	let loss = $derived(fsplDb(km, mhz));
	const W = 600;
	let scale = $derived(W / Math.max(los * 1.15, km * 1.15, 1));
</script>

<div class="demo">
	<h3>How far can it reach?</h3>
	<div class="chips">
		<button onclick={() => { h1 = 1.5; h2 = 1.5; }}>Two people with handhelds</button>
		<button onclick={() => { h1 = 1.5; h2 = 30; }}>Handheld to a repeater on a 30 m tower</button>
		<button onclick={() => { h1 = 1.5; h2 = 10000; }}>Handheld to an airliner at 10 km</button>
	</div>
	<div class="controls">
		<label>Your antenna height: {h1} m <input type="range" min="0.5" max="50" step="0.5" bind:value={h1} /></label>
		<label>Other antenna height: {h2} m <input type="number" min="0" step="any" bind:value={h2} /></label>
		<label>Distance: {km} km <input type="range" min="0.1" max="100" step="0.1" bind:value={km} /></label>
		<label>Frequency (MHz) <input type="number" min="1" step="any" bind:value={mhz} /></label>
	</div>
	<svg class="plot" viewBox="0 0 {W} 90" role="img" aria-label="Line of sight between two antennas">
		<path d="M0,70 Q{W / 2},40 {W},70" fill="none" stroke="var(--good)" stroke-width="2" />
		<rect x={Math.min(W - 4, los * scale)} y="10" width="2" height="70" fill="var(--wave-3)" />
		<text x={Math.min(W - 120, los * scale) + 4} y="20">horizon limit</text>
		<circle cx={Math.min(W - 6, km * scale)} cy="60" r="5" fill={km <= los ? 'var(--wave)' : 'var(--bad)'} />
		<circle cx="6" cy="60" r="5" fill="var(--wave)" />
		<text x="4" y="86">0 km</text>
	</svg>
	<div class="readout">
		<div><b>{horizonKm(h1).toFixed(1)} km</b><span>your radio horizon</span></div>
		<div><b>{los.toFixed(1)} km</b><span>longest line-of-sight path</span></div>
		<div><b class={km <= los ? '' : 'error'}>{km <= los ? 'Within' : 'Beyond'}</b><span>the horizon at {km} km</span></div>
		<div><b>{loss.toFixed(1)} dB</b><span>free-space loss at {km} km</span></div>
	</div>
	<p class="small muted">This assumes smooth earth with nothing in the way. Trees, buildings and hills add their own losses, often 10–30 dB in a town.</p>
</div>
