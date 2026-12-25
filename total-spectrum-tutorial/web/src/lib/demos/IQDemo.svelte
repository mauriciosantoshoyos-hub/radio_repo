<!-- Lesson "iq-sdr": a rotating phasor and its I and Q shadows. -->
<script>
	import { linePath } from '#lib/plot.js';

	let offset = $state(1);
	let amp = $state(0.8);
	let t = $state(0);
	let running = $state(true);
	$effect(() => {
		if (!running) return;
		let id = requestAnimationFrame(function step() {
			t += 1 / 60;
			id = requestAnimationFrame(step);
		});
		return () => cancelAnimationFrame(id);
	});
	let angle = $derived(2 * Math.PI * offset * t * 0.25);
	let iTrace = $derived(Array.from({ length: 200 }, (_, k) => amp * Math.cos(angle - (k / 200) * 2 * Math.PI * offset * 0.25 * 3)));
	let qTrace = $derived(Array.from({ length: 200 }, (_, k) => amp * Math.sin(angle - (k / 200) * 2 * Math.PI * offset * 0.25 * 3)));
</script>

<div class="demo">
	<h3>I/Q: one signal, two shadows</h3>
	<div class="controls">
		<label>Offset from the tuned frequency: {offset > 0 ? '+' : ''}{offset} (above or below the centre)
			<input type="range" min="-3" max="3" step="0.5" bind:value={offset} /></label>
		<label>Amplitude: {amp} <input type="range" min="0.1" max="1" step="0.05" bind:value={amp} /></label>
		<label class="inline"><input type="checkbox" bind:checked={running} /> Animate</label>
	</div>
	<div style="display:grid;grid-template-columns:minmax(8rem,12rem) 1fr;gap:0.75rem;align-items:center">
		<svg class="plot" viewBox="-110 -110 220 220" role="img" aria-label="Phasor">
			<circle cx="0" cy="0" r={amp * 100} fill="none" stroke="var(--line)" />
			<line class="axis" x1="-110" x2="110" y1="0" y2="0" /><line class="axis" y1="-110" y2="110" x1="0" x2="0" />
			<line x1="0" y1="0" x2={amp * 100 * Math.cos(angle)} y2={-amp * 100 * Math.sin(angle)} stroke="var(--wave-2)" stroke-width="3" />
			<circle cx={amp * 100 * Math.cos(angle)} cy={-amp * 100 * Math.sin(angle)} r="5" fill="var(--wave-2)" />
		</svg>
		<svg class="plot" viewBox="0 0 400 140" role="img" aria-label="I and Q over time">
			<path class="w1" d={linePath(iTrace, 400, 60, -1, 1)} transform="translate(0 4)" />
			<path class="w2" d={linePath(qTrace, 400, 60, -1, 1)} transform="translate(0 74)" />
			<text x="4" y="14">I</text><text x="4" y="86">Q</text>
		</svg>
	</div>
	<p class="small muted">With I alone, +1 and −1 look the same. Q, a quarter-cycle behind, tells them apart: that is how an SDR shows signals on both sides of its centre frequency.</p>
</div>
