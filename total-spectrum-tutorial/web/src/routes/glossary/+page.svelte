<script>
	import { glossary } from '#lib/glossary.js';
	let filter = $state('');
	let shown = $derived(glossary.filter((g) => (g.term + ' ' + g.def).toLowerCase().includes(filter.trim().toLowerCase())));
</script>

<h1>Glossary</h1>
<label style="max-width:24rem">Search <input bind:value={filter} placeholder="for example: squelch" /></label>
<dl class="glossary">
	{#each shown as g (g.term)}<dt>{g.term}</dt><dd>{g.def}</dd>{/each}
</dl>
{#if !shown.length}<p class="muted">No term matches “{filter}”.</p>{/if}
