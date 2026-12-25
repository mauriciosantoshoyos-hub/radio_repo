<!-- Lesson "ofdm-mimo": channel capacity from bandwidth, SNR and MIMO streams. -->
<script>
	import { shannonBps } from '#lib/rf.js';

	let mhz = $state(80);
	let snr = $state(25);
	let streams = $state(2);
	let perStream = $derived(shannonBps(mhz * 1e6, snr));
	let total = $derived(perStream * streams);
	const fmt = (/** @type {number} */ bps) => (bps >= 1e9 ? `${(bps / 1e9).toFixed(2)} Gb/s` : `${(bps / 1e6).toFixed(0)} Mb/s`);
</script>

<div class="demo">
	<h3>Shannon's limit</h3>
	<div class="chips">
		{#each [20, 40, 80, 160, 320] as w (w)}<button aria-pressed={mhz === w} onclick={() => (mhz = w)}>{w} MHz</button>{/each}
	</div>
	<div class="controls">
		<label>Signal-to-noise ratio: {snr} dB <input type="range" min="0" max="45" step="1" bind:value={snr} /></label>
		<label>MIMO spatial streams: {streams} <input type="range" min="1" max="8" step="1" bind:value={streams} /></label>
	</div>
	<div class="readout">
		<div><b>{fmt(perStream)}</b><span>most one stream can carry</span></div>
		<div><b>{fmt(total)}</b><span>with {streams} independent streams</span></div>
		<div><b>{(perStream / (mhz * 1e6)).toFixed(1)} b/s/Hz</b><span>spectral efficiency per stream</span></div>
	</div>
	<p class="small muted">Doubling the bandwidth doubles capacity; doubling the power adds only about 1 bit/s/Hz. That is why Wi-Fi 7 went to 320 MHz channels and more streams rather than louder radios.</p>
</div>
