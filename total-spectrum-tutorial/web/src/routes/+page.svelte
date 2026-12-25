<!-- The course map: every unit and lesson with saved progress. -->
<script>
	import { api } from '#lib/api.js';
	import { units, lessons, courseOrder } from '#lib/course.js';
	import { byLesson, doneCount, nextLesson } from '#lib/progress.js';

	let saved = $state(/** @type {Record<string, any>} */ ({}));
	let error = $state('');
	let order = courseOrder().map((l) => l.id);
	let done = $derived(doneCount(order, saved));
	let next = $derived(nextLesson(order, saved));

	async function load() {
		try {
			saved = byLesson((await api('GET', '/api/progress')).lessons);
		} catch (e) {
			error = /** @type {Error} */ (e).message;
		}
	}
	load();

	async function reset() {
		if (!confirm('Forget every quiz score and completed lesson? Your notebook is kept.')) return;
		await api('DELETE', '/api/progress');
		saved = {};
	}
</script>

<h1>Total Spectrum Tutorial</h1>
<p>A hands-on course on how radio works, from what a wave is to Wi-Fi 7, with experiments for your Baofeng UV-9G, Whistler WS1040 and an RTL-SDR. Beginner units first; expert modules at the end.</p>
{#if error}<p class="error">{error}</p>{/if}
<div class="unit">
	<p><b>{done} of {order.length}</b> lessons complete.</p>
	<div class="progressbar"><span style="width:{(done / order.length) * 100}%"></span></div>
	{#if next}<p style="margin-top:0.75rem"><a href="/learn/{next}">{done ? 'Continue' : 'Start'} with “{lessons[next].title}” →</a></p>
	{:else}<p style="margin-top:0.75rem" class="saved">You finished the whole course.</p>{/if}
</div>

{#each units as u, ui (u.id)}
	<section class="unit">
		<h2>Unit {ui + 1}: {u.title} <span class="badge {u.level}">{u.level}</span>
			<span class="small muted">{doneCount(u.lessons, saved)} / {u.lessons.length}</span></h2>
		<p class="muted">{u.blurb}</p>
		<ul class="lessons">
			{#each u.lessons as id (id)}
				{@const l = lessons[id]}
				<li><a href="/learn/{id}">
					<span class="tick" class:done={saved[id]?.completed}>{saved[id]?.completed ? '✓' : ''}</span>
					<span><b>{l.title}</b><br /><span class="small muted">{l.summary}</span></span>
					<span class="small muted">{saved[id]?.total ? `${saved[id].best_score}/${saved[id].total}` : `${l.minutes} min`}</span>
				</a></li>
			{/each}
		</ul>
	</section>
{/each}
<p><button class="quiet" onclick={reset}>Reset my progress</button></p>
