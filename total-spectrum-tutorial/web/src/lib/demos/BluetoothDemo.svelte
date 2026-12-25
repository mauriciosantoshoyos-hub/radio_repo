<!-- Lesson "bluetooth": BLE channels beside Wi-Fi 1, 6 and 11, and Classic hopping. -->
<script>
	import { bleMhz, wifi24Mhz, seededRandom } from '#lib/rf.js';
	import { linX } from '#lib/plot.js';

	let hopping = $state(false);
	let hop = $state(2441);
	let hops = $state(0);
	const x = (/** @type {number} */ mhz) => linX(mhz, 2398, 2484, 600);
	const ble = Array.from({ length: 40 }, (_, i) => ({ i, mhz: bleMhz(i) }));

	$effect(() => {
		if (!hopping) return;
		const rand = seededRandom(7);
		// Classic Bluetooth hops 1600 times a second; slowed here to 8 a second to be visible.
		const id = setInterval(() => {
			hop = 2402 + Math.floor(rand() * 79);
			hops += 1;
		}, 125);
		return () => clearInterval(id);
	});
</script>

<div class="demo">
	<h3>Bluetooth in the 2.4 GHz band</h3>
	<svg class="plot" viewBox="0 0 600 130" role="img" aria-label="BLE channels and Wi-Fi channels">
		{#each [1, 6, 11] as ch (ch)}
			<rect x={x(wifi24Mhz(ch) - 10)} y="10" width={x(wifi24Mhz(ch) + 10) - x(wifi24Mhz(ch) - 10)} height="50" fill="var(--wave-3)" opacity="0.25" />
			<text x={x(wifi24Mhz(ch)) - 26} y="22">Wi-Fi {ch}</text>
		{/each}
		{#each ble as c (c.i)}
			<rect x={x(c.mhz) - 4} y={c.i >= 37 ? 64 : 76} width="8" height={c.i >= 37 ? 30 : 18} fill={c.i >= 37 ? 'var(--wave-2)' : 'var(--wave)'} />
		{/each}
		{#if hopping}<rect x={x(hop) - 3} y="98" width="6" height="16" fill="var(--bad)" />{/if}
		<text x="4" y="126">2398 MHz</text><text x="520" y="126">2484 MHz</text>
	</svg>
	<p class="small"><span style="color:var(--wave-2)">■</span> BLE advertising channels 37, 38, 39 (2402, 2426, 2480 MHz) sit in the gaps between Wi-Fi 1, 6 and 11. <span style="color:var(--wave)">■</span> 37 data channels, 2 MHz apart.</p>
	<label class="inline"><input type="checkbox" bind:checked={hopping} /> Show Classic Bluetooth hopping across 79 channels of 1 MHz (slowed 200×)</label>
	{#if hopping}<p class="small muted">Now on {hop} MHz, hop {hops}. A real link makes 1600 hops a second, so interference on one channel costs only a sliver of time.</p>{/if}
</div>
