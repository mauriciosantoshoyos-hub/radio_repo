<!-- Lesson "rules": the GMRS channel plan and its power limits. -->
<script>
	import { gmrs } from '#lib/bands.js';
	let group = $state('all');
	const groups = ['all', '462 MHz interstitial', '467 MHz interstitial', '462 MHz main', 'Repeater pair'];
	let rows = $derived(group === 'all' ? gmrs : gmrs.filter((c) => c.group === group));
</script>

<div class="demo">
	<h3>GMRS channel explorer</h3>
	<div class="chips">
		{#each groups as g (g)}<button aria-pressed={group === g} onclick={() => (group = g)}>{g === 'all' ? 'All' : g}</button>{/each}
	</div>
	<div class="table-wrap">
		<table>
			<thead><tr><th>Ch</th><th>Frequency (MHz)</th><th>Group</th><th>Most power</th><th>Width</th></tr></thead>
			<tbody>
				{#each rows as c (c.ch)}
					<tr><td>{c.ch}</td><td>{c.mhz.toFixed(4)}{c.repeater ? ` out, ${c.inputMhz.toFixed(4)} in` : ''}</td><td>{c.group}</td><td>{c.watts}</td><td>{c.width}</td></tr>
				{/each}
			</tbody>
		</table>
	</div>
	<p class="small muted">Your UV-9G's most power is 5 W on high, so on channels 1–7 and 15–22 it is always within the limit. On 8–14 it must be on low (0.5 W) and narrow; the UV-9G Programmer's GMRS template sets that for you.</p>
</div>
