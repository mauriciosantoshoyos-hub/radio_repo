<!-- One lesson: its body with demos, experiments, quiz, sources and pager. -->
<script>
	import { page } from '$app/state';
	import { api } from '#lib/api.js';
	import { lessons, neighbours, unitOf } from '#lib/course.js';
	import { experimentsById } from '#lib/experiments.js';
	import { bodies } from '#lib/lessons/index.js';
	import Quiz from '#lib/Quiz.svelte';
	import Experiment from '#lib/Experiment.svelte';

	let id = $derived(page.params.id ?? '');
	let lesson = $derived(lessons[id]);
	let Body = $derived(bodies[/** @type {keyof typeof bodies} */ (id)]);
	let unit = $derived(unitOf(id));
	let near = $derived(neighbours(id));
	let notes = $state(/** @type {Record<string, string> | null} */ (null));
	let progress = $state(/** @type {any} */ (null));

	$effect(() => {
		const current = id;
		notes = null;
		progress = null;
		api('GET', '/api/notes').then((r) => {
			if (current === id) notes = Object.fromEntries(r.notes.map((/** @type {any} */ n) => [n.experiment, n.text]));
		}).catch(() => (notes = {}));
		api('GET', '/api/progress').then((r) => {
			if (current === id) progress = r.lessons.find((/** @type {any} */ p) => p.lesson === current) ?? null;
		}).catch(() => {});
	});

	async function markRead() {
		progress = await api('PUT', `/api/progress/${id}`, { score: 0, total: 0, completed: true });
	}
</script>

{#if !lesson}
	<h1>Lesson not found</h1>
	<p><a href="/">Back to the course</a></p>
{:else}
	<div class="lesson-head">
		<a href="/" class="small">Course</a><span class="small muted">› Unit: {unit?.title}</span>
		<span class="badge {lesson.level}">{lesson.level}</span>
		<span class="small muted">about {lesson.minutes} minutes</span>
		{#if progress?.completed}<span class="saved">✓ Complete</span>{/if}
	</div>
	<h1>{lesson.title}</h1>
	{#key id}
		<Body />

		{#if lesson.experiments.length}
			<h2>Try it with your equipment</h2>
			{#if notes}
				{#each experimentsById(lesson.experiments) as e (e.id)}<Experiment experiment={e} note={notes[e.id] ?? ''} />{/each}
			{:else}<p class="muted">Loading your notebook…</p>{/if}
		{/if}

		<h2>Check yourself</h2>
		<Quiz {lesson} onsaved={(/** @type {any} */ p) => (progress = p)} />
		{#if !progress?.completed}<p class="small muted" style="margin-top:0.75rem">Prefer to skip the quiz? <button class="quiet" onclick={markRead}>Mark as read</button></p>{/if}
	{/key}

	<h2>Sources and further reading</h2>
	<ul>{#each lesson.sources as s (s.url)}<li><a href={s.url} rel="noopener noreferrer" target="_blank">{s.label}</a></li>{/each}</ul>

	<nav class="pager">
		{#if near.prev}<a href="/learn/{near.prev.id}">← {near.prev.title}</a>{:else}<span></span>{/if}
		{#if near.next}<a href="/learn/{near.next.id}">{near.next.title} →</a>{/if}
	</nav>
{/if}
