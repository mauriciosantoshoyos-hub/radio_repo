<!-- A lesson's quiz. Saves the attempt; passing (3 of 4 or better) also
     marks the lesson complete (see spec.md, "Progress"). -->
<script>
	import { api } from '#lib/api.js';
	import { score, passed } from '#lib/progress.js';

	let { lesson, onsaved } = $props();
	// svelte-ignore state_referenced_locally
	let picked = $state(lesson.quiz.map(() => null));
	let checked = $state(false);
	let error = $state('');
	let right = $derived(score(lesson.quiz.map((/** @type {any} */ q) => q.answer), picked));

	async function check() {
		checked = true;
		error = '';
		try {
			const saved = await api('PUT', `/api/progress/${lesson.id}`, { score: right, total: lesson.quiz.length, completed: passed(right, lesson.quiz.length) });
			onsaved?.(saved);
		} catch (e) {
			error = `Your answers are marked, but the score was not saved: ${/** @type {Error} */ (e).message}`;
		}
	}

	function retry() {
		picked = lesson.quiz.map(() => null);
		checked = false;
	}
</script>

<div class="quiz">
	{#each lesson.quiz as q, i (i)}
		<fieldset>
			<legend>{i + 1}. {q.q}</legend>
			{#each q.choices as c, j (j)}
				<label class:right={checked && j === q.answer} class:wrong={checked && picked[i] === j && j !== q.answer}>
					<input type="radio" name="{lesson.id}-q{i}" value={j} bind:group={picked[i]} disabled={checked} /> {c}
				</label>
			{/each}
			{#if checked}<p class="why">{picked[i] === q.answer ? '✓ ' : '✗ '}{q.why}</p>{/if}
		</fieldset>
	{/each}
	{#if checked}
		<p><b>{right} of {lesson.quiz.length} right.</b> {passed(right, lesson.quiz.length) ? 'Lesson complete.' : 'Get 3 out of 4 to complete the lesson.'}</p>
		<button class="quiet" onclick={retry}>Try again</button>
	{:else}
		<button disabled={picked.some((p) => p === null)} onclick={check}>Check my answers</button>
	{/if}
	{#if error}<p class="error" role="alert">{error}</p>{/if}
</div>
