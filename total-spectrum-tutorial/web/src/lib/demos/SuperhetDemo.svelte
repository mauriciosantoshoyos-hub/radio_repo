<!-- Lesson "receivers": where a superheterodyne's oscillator and image fall. -->
<script>
	import { superhet } from '#lib/rf.js';
	import { linX } from '#lib/plot.js';

	let wanted = $state(162.475);
	let ifMhz = $state(10.7);
	let high = $state(true);
	let r = $derived(superhet(wanted * 1e6, ifMhz * 1e6, high));
	let lo = $derived(Math.min(wanted, r.imageHz / 1e6) - ifMhz);
	let hi = $derived(Math.max(wanted, r.imageHz / 1e6) + ifMhz);
	const x = (/** @type {number} */ mhz) => linX(mhz, lo, hi, 600);
</script>

<div class="demo">
	<h3>Superhet tuner</h3>
	<div class="controls">
		<label>Station you want (MHz) <input type="number" step="any" min="1" bind:value={wanted} /></label>
		<label>Intermediate frequency (MHz)
			<select bind:value={ifMhz}><option value={0.455}>0.455 (AM sets)</option><option value={10.7}>10.7 (FM, scanners)</option><option value={21.4}>21.4</option><option value={45}>45</option></select>
		</label>
		<label class="inline"><input type="checkbox" bind:checked={high} /> Oscillator above the station</label>
	</div>
	<svg class="plot" viewBox="0 0 600 90" role="img" aria-label="Wanted signal, oscillator and image">
		<line class="axis" x1="0" x2="600" y1="70" y2="70" />
		<rect x={x(wanted) - 3} y="20" width="6" height="50" fill="var(--wave)" /><text x={x(wanted) - 30} y="14" class="label">wanted</text>
		<rect x={x(r.loHz / 1e6) - 2} y="35" width="4" height="35" fill="var(--wave-3)" /><text x={x(r.loHz / 1e6) - 30} y="30">oscillator</text>
		<rect x={x(r.imageHz / 1e6) - 3} y="20" width="6" height="50" fill="var(--bad)" /><text x={x(r.imageHz / 1e6) - 24} y="14" class="label">image</text>
		<text x="4" y="86">{lo.toFixed(1)} MHz</text><text x="520" y="86">{hi.toFixed(1)} MHz</text>
	</svg>
	<div class="readout">
		<div><b>{(r.loHz / 1e6).toFixed(3)} MHz</b><span>local oscillator</span></div>
		<div><b>{ifMhz} MHz</b><span>what the filters and detector work on</span></div>
		<div><b>{(r.imageHz / 1e6).toFixed(3)} MHz</b><span>image: also lands on the IF, 2 × IF away</span></div>
	</div>
	<p class="small muted">A filter before the mixer must block the image. A strong station at the image frequency that leaks through is heard as if it were on your channel.</p>
</div>
