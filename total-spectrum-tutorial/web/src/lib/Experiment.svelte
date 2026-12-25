<!-- One hands-on experiment with its safety notes and notebook entry.
     note is the saved notebook text; the entry saves on the button. -->
<script>
	import { api } from '#lib/api.js';
	import SdrPanel from '#lib/demos/SdrPanel.svelte';

	let { experiment, note = '' } = $props();
	// svelte-ignore state_referenced_locally
	let text = $state(note);
	let saved = $state('');
	let error = $state('');

	async function save() {
		error = '';
		saved = '';
		try {
			await api('PUT', `/api/notes/${experiment.id}`, { text });
			saved = text.trim() ? 'Saved in your notebook.' : 'Notebook entry removed.';
		} catch (e) {
			error = /** @type {Error} */ (e).message;
		}
	}
</script>

<details class="experiment">
	<summary>
		<span class="device">{experiment.device}</span> {experiment.title}
		<span class="mode">{experiment.transmits ? 'Transmits on GMRS (your licence)' : 'Receive only'}</span>
	</summary>
	<div class="body">
		<p>{experiment.goal}</p>
		<ol>{#each experiment.steps as s, i (i)}<li>{s}</li>{/each}</ol>
		{#if experiment.safety?.length}
			<div class="callout {experiment.transmits ? 'safety' : 'legal'}">
				<p><b>{experiment.transmits ? 'Before you transmit' : 'Keep it legal and safe'}</b></p>
				<ul>{#each experiment.safety as s, i (i)}<li>{s}</li>{/each}</ul>
			</div>
		{/if}
		{#if experiment.sdr}<SdrPanel preset={experiment.sdr.preset} keyup={experiment.sdr.keyup ?? false} title="Spectrum Lab for this experiment" />{/if}
		<label>Notebook: what did you see or hear?
			<textarea bind:value={text} maxlength="20000" placeholder="Date, place, frequencies, signal strength, what surprised you…"></textarea>
		</label>
		<div class="chips" style="margin-top:0.5rem">
			<button onclick={save}>Save to notebook</button>
			{#if saved}<span class="saved">{saved}</span>{/if}
			{#if error}<span class="error">{error}</span>{/if}
		</div>
	</div>
</details>
