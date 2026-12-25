<!-- Draws one or more lines in a box. series: [{ values, cls, label }];
     cls is w1, w2 or w3 (colours from app.css). -->
<script>
	import { linePath, range } from '#lib/plot.js';

	let { series, height = 140, width = 600, min = undefined, max = undefined, caption = '' } = $props();
	let bounds = $derived.by(() => {
		const [lo, hi] = range(series.flatMap((s) => s.values));
		return [min ?? lo, max ?? hi];
	});
</script>

<svg class="plot" viewBox="0 0 {width} {height + (caption ? 16 : 0)}" role="img" aria-label={caption || series.map((s) => s.label).join(', ')}>
	<line class="axis" x1="0" x2={width} y1={height / 2} y2={height / 2} />
	{#each series as s, i (i)}
		<path class={s.cls ?? 'w1'} d={linePath(s.values, width, height - 8, bounds[0], bounds[1])} transform="translate(0 4)" />
	{/each}
	{#if caption}<text x="4" y={height + 12}>{caption}</text>{/if}
</svg>
