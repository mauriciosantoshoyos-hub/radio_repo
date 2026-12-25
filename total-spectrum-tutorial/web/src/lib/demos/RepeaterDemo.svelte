<!-- Lesson "twoway": how a GMRS repeater pair and a tone work together. -->
<script>
	import { gmrs } from '#lib/bands.js';

	const pairs = gmrs.filter((c) => c.repeater);
	const tones = [67.0, 88.5, 100.0, 123.0, 141.3, 156.7];
	let pick = $state(pairs[5]);
	let repeaterTone = $state(141.3);
	let myTone = $state(141.3);
	let keyed = $state(false);
	let opens = $derived(keyed && myTone === repeaterTone);
</script>

<div class="demo">
	<h3>Repeater and tone simulator</h3>
	<div class="controls">
		<label>Repeater pair
			<select bind:value={pick}>{#each pairs as p (p.ch)}<option value={p}>{p.ch}: out {p.mhz.toFixed(3)}, in {p.inputMhz.toFixed(3)}</option>{/each}</select>
		</label>
		<label>The repeater listens for tone (Hz)
			<select bind:value={repeaterTone}>{#each tones as t (t)}<option value={t}>{t.toFixed(1)}</option>{/each}</select>
		</label>
		<label>Your radio sends tone (Hz)
			<select bind:value={myTone}>{#each tones as t (t)}<option value={t}>{t.toFixed(1)}</option>{/each}</select>
		</label>
	</div>
	<button onpointerdown={() => (keyed = true)} onpointerup={() => (keyed = false)} onpointerleave={() => (keyed = false)}
		onkeydown={(e) => e.key === ' ' && (keyed = true)} onkeyup={() => (keyed = false)}>Hold to talk (PTT)</button>
	<svg class="plot" viewBox="0 0 600 130" role="img" aria-label="Your radio, the repeater, and a friend's radio" style="margin-top:0.75rem">
		<rect x="20" y="50" width="70" height="40" rx="6" fill="var(--panel)" stroke="var(--line)" /><text x="30" y="74" class="label">You</text>
		<rect x="265" y="20" width="80" height="50" rx="6" fill="var(--panel)" stroke={opens ? 'var(--good)' : 'var(--line)'} stroke-width="2" /><text x="272" y="50" class="label">Repeater</text>
		<rect x="510" y="50" width="70" height="40" rx="6" fill="var(--panel)" stroke="var(--line)" /><text x="518" y="74" class="label">Friend</text>
		{#if keyed}<path d="M90,60 L265,45" class="w2" /><text x="110" y="40">{pick.inputMhz.toFixed(3)} MHz + {myTone} Hz</text>{/if}
		{#if opens}<path d="M345,45 L510,60" class="w1" /><text x="360" y="40">{pick.mhz.toFixed(3)} MHz</text>{/if}
		<text x="20" y="120">{!keyed ? 'Press the button to transmit.' : opens ? 'The tone matches: the repeater retransmits you, so your friend hears you far beyond your own range.' : 'Wrong tone: the repeater stays silent, and your friend hears nothing.'}</text>
	</svg>
	<p class="small muted">The repeater listens 5 MHz above where it talks. Your radio does the swap for you when the channel is set to "+5 MHz" (the UV-9G Programmer's 15R–22R template does this).</p>
</div>
