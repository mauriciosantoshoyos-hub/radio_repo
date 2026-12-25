<!-- Lesson "wifi": Wi-Fi generations and how channels fit in each band. -->
<script>
	import { wifi24Mhz } from '#lib/rf.js';
	import { linX } from '#lib/plot.js';
	import { wifiGenerations } from '#lib/wifi.js';

	let band = $state('2.4');
	let width = $state(20);
	const bands = { '2.4': [2400, 2483.5], '5': [5150, 5895], '6': [5925, 7125] };
	let fit = $derived(Math.floor((bands[band][1] - bands[band][0]) / width));
	let picked = $state([1, 6, 11]);
	const toggle = (/** @type {number} */ ch) => (picked = picked.includes(ch) ? picked.filter((c) => c !== ch) : [...picked, ch].sort((a, b) => a - b));
	let overlaps = $derived(picked.some((a, i) => picked.slice(i + 1).some((b) => Math.abs(wifi24Mhz(a) - wifi24Mhz(b)) < 20)));
	const x = (/** @type {number} */ mhz) => linX(mhz, 2395, 2490, 600);
</script>

<div class="demo">
	<h3>Wi-Fi generations</h3>
	<div class="table-wrap">
		<table>
			<thead><tr><th>Name</th><th>Standard</th><th>Year</th><th>Bands</th><th>Widest channel</th><th>Densest QAM</th><th>Top PHY rate</th></tr></thead>
			<tbody>
				{#each wifiGenerations as g (g.std)}
					<tr><td>{g.name}</td><td>{g.std}</td><td>{g.year}</td><td>{g.bands}</td><td>{g.width} MHz</td><td>{g.qam}</td><td>{g.rate}</td></tr>
				{/each}
			</tbody>
		</table>
	</div>
	<h3>2.4 GHz channel overlap</h3>
	<p class="small">Click channels to place access points. Each is about 20 MHz wide but only 5 MHz from its neighbour.</p>
	<div class="chips">
		{#each Array.from({ length: 13 }, (_, k) => k + 1) as ch (ch)}<button aria-pressed={picked.includes(ch)} onclick={() => toggle(ch)}>{ch}</button>{/each}
	</div>
	<svg class="plot" viewBox="0 0 600 110" role="img" aria-label="2.4 GHz Wi-Fi channels">
		<line class="axis" x1="0" x2="600" y1="90" y2="90" />
		{#each picked as ch, i (ch)}
			<path d="M{x(wifi24Mhz(ch) - 11)},90 Q{x(wifi24Mhz(ch))},{10 + (i % 2) * 10} {x(wifi24Mhz(ch) + 11)},90" fill="var(--wave)" opacity="0.35" stroke="var(--wave)" />
			<text x={x(wifi24Mhz(ch)) - 6} y="84" class="label">{ch}</text>
		{/each}
		<text x="4" y="104">2400 MHz</text><text x="520" y="104">2483.5 MHz</text>
	</svg>
	<p class={overlaps ? 'error' : 'saved'}>{overlaps ? 'Some of these overlap: they interfere with each other. In the US only 1, 6 and 11 avoid that.' : 'No overlap.'}</p>
	<h3>How many channels fit?</h3>
	<div class="chips">
		{#each Object.keys(bands) as b (b)}<button aria-pressed={band === b} onclick={() => (band = b)}>{b} GHz</button>{/each}
		{#each [20, 40, 80, 160, 320] as w (w)}<button aria-pressed={width === w} onclick={() => (width = w)}>{w} MHz</button>{/each}
	</div>
	<p>At most <b>{fit}</b> non-overlapping {width} MHz channel{fit === 1 ? '' : 's'} fit in the {band} GHz band ({bands[band][1] - bands[band][0]} MHz wide) {width === 320 && band !== '6' ? '— in practice 320 MHz channels exist only at 6 GHz' : ''}{fit === 0 ? ': none' : ''}. Real channel plans have gaps and rules, so the true count is a little lower.</p>
</div>
