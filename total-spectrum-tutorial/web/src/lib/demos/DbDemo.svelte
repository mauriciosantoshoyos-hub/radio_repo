<!-- Lesson "decibels": watts, dBm and adding gains and losses. -->
<script>
	import { wattsToDbm, dbmToWatts } from '#lib/rf.js';

	let watts = $state(5);
	let antennaDb = $state(0);
	let cableDb = $state(1);
	let dbm = $derived(wattsToDbm(watts));
	let out = $derived(dbm + antennaDb - cableDb);
	const fmt = (/** @type {number} */ w) => (w >= 1 ? `${w.toPrecision(3)} W` : w >= 1e-3 ? `${(w * 1e3).toPrecision(3)} mW` : w >= 1e-6 ? `${(w * 1e6).toPrecision(3)} µW` : `${w.toExponential(2)} W`);
	const ladder = [50, 5, 1, 0.5, 0.001, 1e-9, 1e-13];
</script>

<div class="demo">
	<h3>Decibel calculator</h3>
	<div class="chips">
		<button aria-pressed={watts === 5} onclick={() => (watts = 5)}>UV-9G high (5 W)</button>
		<button aria-pressed={watts === 1} onclick={() => (watts = 1)}>UV-9G mid (1 W)</button>
		<button aria-pressed={watts === 0.5} onclick={() => (watts = 0.5)}>UV-9G low (0.5 W)</button>
		<button aria-pressed={watts === 50} onclick={() => (watts = 50)}>GMRS mobile limit (50 W)</button>
	</div>
	<div class="controls">
		<label>Transmitter power (W) <input type="number" min="0.000001" step="any" bind:value={watts} /></label>
		<label>Antenna gain: {antennaDb} dB <input type="range" min="-10" max="10" step="0.5" bind:value={antennaDb} /></label>
		<label>Cable and connector loss: {cableDb} dB <input type="range" min="0" max="10" step="0.5" bind:value={cableDb} /></label>
	</div>
	<div class="readout">
		<div><b>{dbm.toFixed(1)} dBm</b><span>transmitter power</span></div>
		<div><b>{out.toFixed(1)} dBm</b><span>radiated (power + gain − loss)</span></div>
		<div><b>{fmt(dbmToWatts(out))}</b><span>radiated, in watts</span></div>
	</div>
	<table>
		<thead><tr><th>Power</th><th>dBm</th><th>Example</th></tr></thead>
		<tbody>
			{#each ladder as w, i (w)}
				<tr><td>{fmt(w)}</td><td>{wattsToDbm(w).toFixed(0)}</td>
					<td>{['GMRS mobile/base limit', 'UV-9G on high', 'UV-9G on mid', 'UV-9G on low, and the 467 MHz interstitial limit', 'one milliwatt: 0 dBm', 'a strong signal at a receiver', 'a weak but usable FM signal'][i]}</td></tr>
			{/each}
		</tbody>
	</table>
	<p class="small muted">Every 3 dB doubles the power, every 10 dB multiplies it by ten. Gains and losses in dB simply add up.</p>
</div>
