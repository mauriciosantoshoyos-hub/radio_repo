<!-- Lessons "propagation" and "link-budget": a full link budget. -->
<script>
	import { linkBudget, sensitivityDbm, thermalNoiseDbm, freeSpaceRangeKm, wattsToDbm } from '#lib/rf.js';

	let watts = $state(5);
	let mhz = $state(462.6);
	let km = $state(3);
	let txGain = $state(0);
	let rxGain = $state(0);
	let losses = $state(20);
	let bwKhz = $state(16);
	let nf = $state(7);
	let snrNeed = $state(12);
	let sens = $derived(sensitivityDbm(bwKhz * 1e3, nf, snrNeed));
	let b = $derived(linkBudget({ txWatts: watts, txGainDbi: txGain, rxGainDbi: rxGain, lossesDb: losses, km, mhz, sensitivityDbm: sens }));
	let range = $derived(freeSpaceRangeKm(wattsToDbm(watts) + txGain + rxGain - losses - sens, mhz));
</script>

<div class="demo">
	<h3>Link budget</h3>
	<div class="chips">
		<button onclick={() => { watts = 5; mhz = 462.6; bwKhz = 16; losses = 20; }}>UV-9G to UV-9G, GMRS, through a town</button>
		<button onclick={() => { watts = 0.5; mhz = 467.6; bwKhz = 11; losses = 20; }}>Channel 8–14 at 0.5 W</button>
		<button onclick={() => { watts = 0.1; mhz = 2440; bwKhz = 20000; snrNeed = 25; losses = 10; km = 0.03; }}>Wi-Fi across the house</button>
	</div>
	<div class="controls">
		<label>Power (W) <input type="number" min="0.0001" step="any" bind:value={watts} /></label>
		<label>Frequency (MHz) <input type="number" min="1" step="any" bind:value={mhz} /></label>
		<label>Distance: {km} km <input type="range" min="0.01" max="50" step="0.01" bind:value={km} /></label>
		<label>Extra losses (walls, trees, body): {losses} dB <input type="range" min="0" max="60" step="1" bind:value={losses} /></label>
		<label>Antenna gains, dBi: TX {txGain}, RX {rxGain}
			<span style="display:flex;gap:0.5rem"><input type="range" min="-10" max="15" step="0.5" bind:value={txGain} /><input type="range" min="-10" max="15" step="0.5" bind:value={rxGain} /></span></label>
		<label>Receiver bandwidth (kHz) <input type="number" min="0.1" step="any" bind:value={bwKhz} /></label>
		<label>Receiver noise figure: {nf} dB <input type="range" min="1" max="15" step="0.5" bind:value={nf} /></label>
		<label>SNR the mode needs: {snrNeed} dB <input type="range" min="0" max="35" step="1" bind:value={snrNeed} /></label>
	</div>
	<div class="readout">
		<div><b>{b.eirpDbm.toFixed(1)} dBm</b><span>radiated (EIRP)</span></div>
		<div><b>{b.pathLossDb.toFixed(1)} dB</b><span>free-space loss</span></div>
		<div><b>{b.receivedDbm.toFixed(1)} dBm</b><span>arriving at the receiver</span></div>
		<div><b>{thermalNoiseDbm(bwKhz * 1e3).toFixed(1)} dBm</b><span>thermal noise in that bandwidth</span></div>
		<div><b>{sens.toFixed(1)} dBm</b><span>receiver sensitivity</span></div>
		<div><b class={b.marginDb >= 0 ? 'saved' : 'error'}>{b.marginDb.toFixed(1)} dB</b><span>{b.marginDb >= 0 ? 'margin: it works' : 'short: it fails'}</span></div>
		<div><b>{range < 1 ? `${(range * 1000).toFixed(0)} m` : `${range.toFixed(1)} km`}</b><span>predicted range with these losses</span></div>
	</div>
	<p class="small muted">Free space plus a lump of "extra losses" is a rough model. Real paths also depend on the horizon and the terrain, so treat the range as an estimate to test, not a promise.</p>
</div>
