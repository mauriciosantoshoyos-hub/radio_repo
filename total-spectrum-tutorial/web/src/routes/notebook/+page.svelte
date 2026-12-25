<!-- Every notebook entry, newest first, linked to its lesson. -->
<script>
	import { api } from '#lib/api.js';
	import { experiments } from '#lib/experiments.js';
	import { courseOrder } from '#lib/course.js';

	let notes = $state(/** @type {any[] | null} */ (null));
	let error = $state('');
	const lessonFor = (/** @type {string} */ exp) => courseOrder().find((l) => l.experiments.includes(exp));
	const titleOf = (/** @type {string} */ exp) => experiments.find((e) => e.id === exp)?.title ?? exp;
	api('GET', '/api/notes').then((r) => (notes = r.notes)).catch((e) => (error = e.message));
</script>

<h1>Lab notebook</h1>
<p>What you wrote in each experiment. Edit an entry from its lesson.</p>
{#if error}<p class="error">{error}</p>
{:else if notes === null}<p class="muted">Loading…</p>
{:else if notes.length === 0}<p class="muted">Nothing yet. Open a lesson, try an experiment, and save what you saw.</p>
{:else}
	{#each notes as n (n.experiment)}
		{@const l = lessonFor(n.experiment)}
		<div class="unit">
			<h3 style="margin-top:0">{titleOf(n.experiment)}</h3>
			<p class="small muted">{new Date(n.updated_at * 1000).toLocaleString()}{#if l} · <a href="/learn/{l.id}">{l.title}</a>{/if}</p>
			<p style="white-space:pre-wrap">{n.text}</p>
		</div>
	{/each}
{/if}
