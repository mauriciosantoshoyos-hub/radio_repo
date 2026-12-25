<script>
	import TrunkingDemo from '#lib/demos/TrunkingDemo.svelte';
</script>

<p>A county sheriff, fire department, schools and road crews might need forty separate groups, but rarely more than a few talk at the same moment. <b>Trunking</b> lets a small pool of frequencies serve them all, the way a few phone lines can serve a whole office.</p>

<h2>Control channel and talkgroups</h2>
<p>A trunked site has one <b>control channel</b> that transmits data nonstop, and several voice channels. Users don't pick frequencies; they pick a <b>talkgroup</b>, a numbered group such as "Fire Dispatch". When someone presses PTT, the radio asks on the control channel; the controller grants a free voice channel; every radio in that talkgroup jumps there for the conversation and back afterwards.</p>

<TrunkingDemo />

<h2>Following along with a scanner</h2>
<p>Your WS1040 does the same as a system radio, without transmitting: it listens to the control channel, reads every grant, and jumps to the voice channel when a talkgroup you have enabled is granted. That is why the scanner needs the system's control-channel frequencies and the talkgroup IDs: the St. Lucie County files made earlier hold both.</p>
<p>Large systems have many sites. Florida's statewide system (SLERS) and county P25 systems use <b>simulcast</b> (several towers transmitting the same signal together) and many sites, so the scanner must be programmed for the site nearest you.</p>

<h2>Phase I, Phase II and encryption</h2>
<p><b>P25 Phase I</b> carries one conversation per 12.5 kHz channel (C4FM). <b>Phase II</b> fits two conversations in the same width by giving each alternate time slots (TDMA). A scanner must support Phase II to hear Phase II talkgroups. Some talkgroups are <b>encrypted</b>: no legal scanner can play them, and you should never try.</p>
<div class="callout legal"><p>Florida law (s. 843.16) bars a radio tuned to police or fire frequencies in a vehicle or business unless you are exempt. Listen at home.</p></div>
