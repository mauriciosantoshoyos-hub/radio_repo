<!-- Lesson "trunking": a control channel handing out voice channels. -->
<script>
	const steps = [
		['Idle', 'The control channel transmits nonstop. Every radio on the system listens to it while idle.'],
		['Request', 'A deputy in talkgroup "SLSO Dispatch" presses PTT. The radio sends a short request on the control channel.'],
		['Grant', 'The site controller picks a free voice channel and announces: talkgroup SLSO Dispatch → voice channel 3.'],
		['Talk', 'Every radio in that talkgroup jumps to voice channel 3 and hears the deputy. Other talkgroups are not disturbed.'],
		['Follow', 'Your WS1040, tracking the control channel, saw the grant too, so it jumps to channel 3 and plays it if the talkgroup is in your list.'],
		['Release', 'PTT released: after a short hang time the channel goes back into the pool for anyone else.']
	];
	let i = $state(0);
	let voice = $derived(i >= 3 && i <= 4);
</script>

<div class="demo">
	<h3>Trunked radio, step by step</h3>
	<svg class="plot" viewBox="0 0 600 150" role="img" aria-label="Control channel and voice channels">
		<rect x="10" y="10" width="580" height="24" rx="4" fill="var(--wave-3)" opacity={i === 1 || i === 2 ? 1 : 0.6} />
		<text x="18" y="27" class="label">Control channel: {i === 1 ? 'request from a radio' : i === 2 ? 'GRANT: SLSO Dispatch → ch 3' : 'idle data'}</text>
		{#each [1, 2, 3, 4] as ch (ch)}
			<rect x="10" y={34 + ch * 26} width="580" height="20" rx="4" fill={ch === 3 && voice ? 'var(--wave)' : 'var(--panel)'} stroke="var(--line)" />
			<text x="18" y={49 + ch * 26}>Voice channel {ch}{ch === 3 && voice ? ': SLSO Dispatch talking' : ch === 1 ? ': busy, another talkgroup' : ''}</text>
		{/each}
	</svg>
	<p><b>{i + 1}. {steps[i][0]}.</b> {steps[i][1]}</p>
	<div class="chips">
		<button class="quiet" disabled={i === 0} onclick={() => (i -= 1)}>Back</button>
		<button disabled={i === steps.length - 1} onclick={() => (i += 1)}>Next step</button>
	</div>
	<p class="small muted">The talkgroup and channel names are made up for the demo.</p>
</div>
