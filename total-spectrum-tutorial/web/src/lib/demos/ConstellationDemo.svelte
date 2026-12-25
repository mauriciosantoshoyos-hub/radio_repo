<!-- Lesson "digital": QAM constellations and what noise does to them. -->
<script>
	import { qamPoints, simulateQam, seededRandom } from '#lib/rf.js';

	let m = $state(16);
	let snr = $state(20);
	let seed = $state(1);
	let points = $derived(qamPoints(m));
	let run = $derived(simulateQam(m, snr, 600, seededRandom(seed)));
	const S = 300;
	const scale = (/** @type {number} */ v) => S / 2 + v * (S / 2.6);
	const names = { 4: 'QPSK (Bluetooth EDR-like)', 16: '16-QAM', 64: '64-QAM (Wi-Fi 4)', 256: '256-QAM (Wi-Fi 5)', 1024: '1024-QAM (Wi-Fi 6)', 4096: '4096-QAM (Wi-Fi 7)' };
</script>

<div class="demo">
	<h3>Constellation and noise</h3>
	<div class="chips">
		{#each [4, 16, 64, 256, 1024, 4096] as k (k)}<button aria-pressed={m === k} onclick={() => (m = k)}>{names[k]}</button>{/each}
	</div>
	<div class="controls">
		<label>Signal-to-noise ratio: {snr} dB <input type="range" min="0" max="45" step="1" bind:value={snr} /></label>
		<button class="quiet" onclick={() => (seed += 1)}>Send another burst</button>
	</div>
	<svg class="plot" viewBox="0 0 {S} {S}" style="max-width:22rem;margin:auto" role="img" aria-label="Received symbols">
		<line class="axis" x1="0" x2={S} y1={S / 2} y2={S / 2} /><line class="axis" y1="0" y2={S} x1={S / 2} x2={S / 2} />
		{#each run.received as r, i (i)}
			<circle class="dot" class:bad={!r.ok} cx={scale(r.i)} cy={scale(-r.q)} r="1.6" opacity="0.7" />
		{/each}
		{#if m <= 256}{#each points as p (p.bits)}<circle class="ideal" cx={scale(p.i)} cy={scale(-p.q)} r="2.5" />{/each}{/if}
		<text x="4" y="12">I (in phase) →</text><text x={S / 2 + 4} y={S - 4}>Q ↑</text>
	</svg>
	<div class="readout">
		<div><b>{Math.log2(m)} bits</b><span>per symbol</span></div>
		<div><b>{((run.errors / 600) * 100).toFixed(1)}%</b><span>symbols decoded wrong (red)</span></div>
	</div>
	<p class="small muted">More points carry more bits per symbol but sit closer together, so they need a cleaner signal. Wi-Fi picks the densest constellation the link's SNR allows, moment to moment.</p>
</div>
